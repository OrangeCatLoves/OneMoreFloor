// Package the standalone preview with the same Three.js version as draft 1.
// No build tool, npm install, CDN dependency at runtime, or game files required.
import {mkdir,copyFile,writeFile,readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../..');
const out=path.join(root,'art-source/characters/preview');
const files={
 'build/three.module.js':'vendor/three.module.js',
 'examples/jsm/loaders/GLTFLoader.js':'vendor/addons/loaders/GLTFLoader.js',
 'examples/jsm/loaders/DRACOLoader.js':'vendor/addons/loaders/DRACOLoader.js',
 'examples/jsm/controls/OrbitControls.js':'vendor/addons/controls/OrbitControls.js',
 'examples/jsm/environments/RoomEnvironment.js':'vendor/addons/environments/RoomEnvironment.js',
 'examples/jsm/utils/BufferGeometryUtils.js':'vendor/addons/utils/BufferGeometryUtils.js',
 'examples/jsm/libs/draco/gltf/draco_wasm_wrapper.js':'vendor/draco/draco_wasm_wrapper.js',
 'examples/jsm/libs/draco/gltf/draco_decoder.wasm':'vendor/draco/draco_decoder.wasm',
 'examples/jsm/libs/draco/gltf/draco_decoder.js':'vendor/draco/draco_decoder.js',
 'LICENSE':'vendor/THREE-LICENSE.txt'
};
await mkdir(out,{recursive:true});
await Promise.all(Object.entries(files).map(async([src,dest])=>{
 const target=path.join(out,dest);await mkdir(path.dirname(target),{recursive:true});
 try{if((await readFile(target)).length>50)return;}catch{}
 const r=await fetch('https://cdn.jsdelivr.net/npm/three@0.160.0/'+src);
 if(!r.ok)throw Error(src+': '+r.status);
 await writeFile(target,Buffer.from(await r.arrayBuffer()));console.log('Cached '+dest);
}));
await copyFile(path.join(root,'tools/blender/characters/preview/cast-v2.html'),path.join(out,'index.html'));
await mkdir(path.join(out,'references'),{recursive:true});
for(const [key,name]of Object.entries({reverse:'reverse_03',stage:'stage_02',wide:'wide_01'}))
 await copyFile(path.join(root,'art-source/concept/floors/trivia/trivia_tier1_game-show-'+name+'.png'),path.join(out,'references',key+'.png'));
console.log('Preview packaged: '+out);
