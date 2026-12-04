/** Uniform integer sampling by masking and rejecting excess values. */
export function randomSeed(low:number,high:number,draw=()=>crypto.getRandomValues(new Uint32Array(1))[0]):number {
  const count=high-low+1;
  if(!Number.isSafeInteger(low)||!Number.isSafeInteger(high)||count<1||count>2**32)throw new RangeError("Invalid seed range");
  if(count===1)return low;
  const mask=(2**Math.ceil(Math.log2(count))-1)>>>0;
  let sample:number;
  do {sample=(draw()&mask)>>>0;} while(sample>=count);
  return low+sample;
}