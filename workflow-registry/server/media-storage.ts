/** Private R2 media storage using the same S3-compatible SDK as the original RenderLab.
 * No credentials in browser code. Keys are restricted to a single generated run prefix.
 */
import {createHash} from "node:crypto";
import {S3Client,PutObjectCommand,GetObjectCommand,ListObjectsV2Command,DeleteObjectCommand} from "@aws-sdk/client-s3";
export interface MediaStore {
  put(run:string,file:string,bytes:Uint8Array,contentType:string):Promise<void>;
  get(run:string,file:string):Promise<{bytes:Uint8Array;contentType:string}>;
  removeRun(run:string):Promise<void>;
}
const RUN=/^\d{8}-\d{9}-[0-9a-f]{4}$/;
const FILE=/^(input|out)-[a-z0-9_-]+\.[a-z0-9]{1,5}$/;
function prefix(run:string) {
  if(!RUN.test(run))throw new Error("Invalid run ID");
  return "v1/history/"+run+"/";
}
function objectKey(run:string,file:string) {
  if(!FILE.test(file))throw new Error("Invalid media filename");
  return prefix(run)+file;
}
const digest=(data:Uint8Array)=>createHash("sha256").update(data).digest("hex");
type Client=Pick<S3Client,"send">;
export class R2MediaStore implements MediaStore {
  private client:Client; private bucket:string;
  constructor(client:Client,bucket:string) {
    this.client=client; this.bucket=bucket;
    if(!/^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$/.test(bucket))throw new Error("Invalid R2 bucket name");
  }
  static fromEnv(env=process.env) {
    const {R2_ACCOUNT_ID:account,R2_ACCESS_KEY_ID:accessKeyId,R2_SECRET_ACCESS_KEY:secretAccessKey,R2_BUCKET_NAME:bucket}=env;
    if(!account||!/^[a-f0-9]{32}$/i.test(account)||!accessKeyId||!secretAccessKey||!bucket)
      throw new Error("R2 configuration is incomplete");
    const client=new S3Client({region:"auto",endpoint:"https://"+account+".r2.cloudflarestorage.com",
      credentials:{accessKeyId,secretAccessKey},forcePathStyle:true,maxAttempts:3,
      requestChecksumCalculation:"WHEN_REQUIRED",responseChecksumValidation:"WHEN_REQUIRED"});
    return new R2MediaStore(client,bucket);
  }
  async put(run:string,file:string,bytes:Uint8Array,contentType:string) {
    const Key=objectKey(run,file);
    await this.client.send(new PutObjectCommand({Bucket:this.bucket,Key,Body:bytes,ContentType:contentType,Metadata:{sha256:digest(bytes)}}));
    // Read-back verification before acknowledging a durable copy. Retries use the same key.
    const read=await this.get(run,file);
    if(read.bytes.length!==bytes.length||digest(read.bytes)!==digest(bytes))throw new Error("R2 copy verification failed");
  }
  async get(run:string,file:string) {
    const result=await this.client.send(new GetObjectCommand({Bucket:this.bucket,Key:objectKey(run,file)}));
    if(!result.Body)throw new Error("Missing media body");
    const bytes=await result.Body.transformToByteArray();
    if(result.Metadata?.sha256!==digest(bytes))throw new Error("R2 media checksum mismatch");
    return {bytes,contentType:result.ContentType||"application/octet-stream"};
  }
  async removeRun(run:string) {
    const Prefix=prefix(run);
    // Enumerate only this run. Abort if an unexpected key is returned; do not touch other data.
    // Each pass starts at the beginning, making partial deletes safely retryable.
    for(;;){
      const result=await this.client.send(new ListObjectsV2Command({Bucket:this.bucket,Prefix,MaxKeys:1000}));
      const keys=(result.Contents??[]).map(o=>o.Key);
      if(keys.length===0){
        if(result.IsTruncated)throw new Error("Invalid R2 listing");
        return;
      }
      for(const Key of keys){
        if(!Key||!Key.startsWith(Prefix)||!FILE.test(Key.slice(Prefix.length)))throw new Error("Unexpected key in run prefix");
        await this.client.send(new DeleteObjectCommand({Bucket:this.bucket,Key}));
      }
    }
  }
}
