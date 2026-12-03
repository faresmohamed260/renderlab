import {S3Client,ListObjectsV2Command,GetObjectCommand,DeleteObjectCommand} from "@aws-sdk/client-s3";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
const p=JSON.parse(readFileSync(0,"utf8"));
const e=process.env,bucket=e.R2_BUCKET_NAME;
const c=new S3Client({region:"auto",endpoint:"https://"+e.R2_ACCOUNT_ID+".r2.cloudflarestorage.com",credentials:{accessKeyId:e.R2_ACCESS_KEY_ID,secretAccessKey:e.R2_SECRET_ACCESS_KEY},forcePathStyle:true,maxAttempts:2,requestChecksumCalculation:"WHEN_REQUIRED",responseChecksumValidation:"WHEN_REQUIRED"});
let cursor,all=[];
do{
 const r=await c.send(new ListObjectsV2Command({Bucket:bucket,Prefix:"v1/history/",ContinuationToken:cursor}));
 all.push(...(r.Contents??[]));cursor=r.NextContinuationToken;
 if(all.length>10000)throw Error("Audit bound exceeded");
}while(cursor);
const candidates=[];
for(const item of all){
 const m=/^v1\/history\/(\d{8}-\d{9}-[a-f0-9]{4})\/input-image-1\.png$/.exec(item.Key??"");
 if(!m||item.Size!==p.size||!item.LastModified||item.LastModified<new Date(p.start)||item.LastModified>new Date(p.end)||p.known.includes(m[1]))continue;
 const prefix="v1/history/"+m[1]+"/";
 if(all.filter(x=>x.Key.startsWith(prefix)).length!==1)continue;
 const r=await c.send(new GetObjectCommand({Bucket:bucket,Key:item.Key}));
 const b=await r.Body.transformToByteArray();
 const sha=createHash("sha256").update(b).digest("hex");
 if(sha===p.sha&&r.Metadata?.sha256===sha)candidates.push({key:item.Key,run:m[1],sha,size:item.Size,lastModified:item.LastModified.toISOString(),etag:item.ETag});
}
if(p.delete){
 if(candidates.length!==1||JSON.stringify(candidates[0])!==JSON.stringify(p.delete))throw Error("Evidence changed; refusing deletion");
 const item=candidates[0];
 await c.send(new DeleteObjectCommand({Bucket:bucket,Key:item.key,IfMatch:item.etag}));
 const r=await c.send(new ListObjectsV2Command({Bucket:bucket,Prefix:"v1/history/"+item.run+"/"}));
 if(r.Contents?.length)throw Error("Deletion not confirmed");
 console.log(JSON.stringify({deleted:item.key,remaining:0}));
}else console.log(JSON.stringify({objects:all.length,candidates}));
