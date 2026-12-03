import type {CatalogMode,CatalogResponse,Field,Rule,FieldValue,Variant} from "../../../docs/playground/contract";
export type Mode=CatalogMode&{transport:"preprocess"|"workflow";constraints:readonly {op:"productMax";fields:[string,string];max:number;message:string}[]};
export type Catalog=Omit<CatalogResponse,"models">&{models:readonly {id:string;name:string;modes:readonly Mode[]}[]};
export type Values=Record<string,FieldValue|undefined>;
export type Files=Record<string,File[]>;
export type {Field,Rule,Variant};
export function present(v:unknown){return v!==undefined&&v!==null&&(typeof v!=="string"||v.trim()!=="")&&(!Array.isArray(v)||v.length>0)}
export function matches(rule:Rule|undefined,values:Record<string,unknown>):boolean{
 if(!rule)return true;
 switch(rule.op){
 case "all":return rule.rules.every(r=>matches(r,values));
 case "any":return rule.rules.some(r=>matches(r,values));
 case "not":return !matches(rule.rule,values);
 case "present":return present(values[rule.field]);
 case "eq":return values[rule.field]===rule.value;
 case "count":{const v=values[rule.field];const n=Array.isArray(v)?v.length:0;return n>=(rule.min??0)&&n<=(rule.max??Infinity)}
 }
}
export function defaults(mode:Mode):Values{return Object.fromEntries(mode.fields.filter(f=>f.default!==undefined).map(f=>[f.id,f.default]))}
export function prune(mode:Mode,values:Values,files:Files){
 const v={...values},fs={...files};
 for(const f of mode.fields)if(!matches(f.visibleWhen,{...v,...fs})){delete v[f.id];delete fs[f.id]}
 return {values:v,files:fs}
}
