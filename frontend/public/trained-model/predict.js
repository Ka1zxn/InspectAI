const bytes=b=>Uint8Array.from(atob(b),c=>c.charCodeAt(0))
let session
async function init(){
 const ort=await import(URL.createObjectURL(new Blob([bytes(window.ortModule)],{type:"text/javascript"})))
 ort.env.wasm.wasmPaths={mjs:new URL('./ort-wasm-simd-threaded.mjs',location.href).href,wasm:new URL('./ort-wasm-simd-threaded.wasm',location.href).href}
 ort.env.wasm.numThreads=1
 ort.env.wasm.proxy=false
 ort.env.wasm.wasmBinary=bytes(window.ortBinary)
 const graph=new Uint8Array(window.modelSize)
 let offset=0
 for(const b of window.graphParts){const chunk=bytes(b);graph.set(chunk,offset);offset+=chunk.length}
 if(offset!==graph.length)throw Error("Incomplete model. Extract the entire ZIP.")
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",graph)),v=>v.toString(16).padStart(2,"0")).join("")
 if(hash!==window.inspectModel.sha256)throw Error("Model checksum mismatch.")
 const net=await ort.InferenceSession.create(graph,{executionProviders:["wasm"],enableCpuMemArena:false})
 window.graphParts=[];window.ortBinary=null
 return {ort,net}
}
window.inspectModel.predict=async rgba=>{
 session??=init()
 const {ort,net}=await session
 const x=new Uint8Array(224*224*3)
 for(let i=0,j=0;i<rgba.length;i+=4){x[j++]=rgba[i];x[j++]=rgba[i+1];x[j++]=rgba[i+2]}
 const out=await net.run({rgb:new ort.Tensor("uint8",x,[1,224,224,3])})
 const field=out.field.data.slice()
 return {field,n:28,pixel:window.inspectModel.pixel,score:Math.max(...field)}
}
