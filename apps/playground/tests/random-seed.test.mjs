import {test} from "node:test";
import assert from "node:assert/strict";
import {randomSeed} from "../lib/random-seed.ts";
test("rejection sampling rejects excess values without scaling or modulo bias",()=>{
  const words=[7,6,4];let i=0;
  assert.equal(randomSeed(1,5,()=>words[i++]),5);
  assert.equal(i,3);
  for(let sample=0;sample<5;sample++)assert.equal(randomSeed(1,5,()=>sample),sample+1);
});
test("inclusive bounds, singleton, full uint32 and invalid ranges",()=>{
  assert.equal(randomSeed(1,2147483647,()=>0),1);
  assert.equal(randomSeed(1,2147483647,()=>2147483646),2147483647);
  assert.equal(randomSeed(0,4294967295,()=>4294967295),4294967295);
  assert.equal(randomSeed(42,42,()=>{throw new Error("unneeded draw")}),42);
  for(const [low,high] of [[2,1],[0,4294967296],[.5,2]])assert.throws(()=>randomSeed(low,high),RangeError);
});