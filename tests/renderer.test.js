'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../ui/renderer.js'),'utf8');
const meshRaster=vm.runInNewContext(source+'\nmeshRaster');
const rgba=[255,0,0,255,0,255,0,255,0,0,255,255,255,255,255,0];
const texture={w:2,h:2,rgba};
function viewport(){
 const output=new Uint8ClampedArray(64);
 const buffer=meshRaster(4,4,output);
 buffer.clear();
 return {buffer,read:(x,y)=>Array.from(output.slice(4*(y*4+x),4*(y*4+x+1))),
  face:(z,uv,color=[1,1,1,1],tex=texture)=>buffer.triangle(
   [0,0,z],[4,0,z],[0,4,z],...uv,color,tex,1)};
}
test('interpolate original UV, including negative and repeating coordinates',()=>{
 const {face,read}=viewport();
 face(0,[[-1,1],[0,1],[-1,2]]);
 assert.ok(read(0,0)[0]>200);
 assert.ok(read(2,0)[1]>200);
 assert.ok(read(0,2)[2]>200);
 assert.equal(read(3,3)[3],0);
});
test('transparent texels do not write depth, hidden triangles stay hidden',()=>{
 const {face,read,buffer}=viewport();
 const uv=(u,v)=>Array(3).fill([u,v]);
 face(2,uv(.8,.8));
 face(1,uv(0,0));
 face(0,uv(.6,0));
 assert.ok(read(0,0)[0]>200);
 face(3,uv(.6,0),[1,1,1,.5]);
 const [r,g,b,a]=read(0,0);
 assert.ok(Math.abs(r-g)<=1&&g>100&&b===0&&a===255);
 buffer.clear();
 face(-10,uv(0,0),[.5,.25,1,1],null);
 assert.ok(read(0,0)[2]>200&&read(0,0)[0]<128);
});
