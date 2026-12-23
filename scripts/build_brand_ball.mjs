import { NodeIO } from '@gltf-transform/core';
import { weld, simplifyPrimitive, dedup, prune } from '@gltf-transform/functions';
import { MeshoptSimplifier } from 'meshoptimizer';
import { build } from 'esbuild';
import sharp from 'sharp';
import { readFile, writeFile, mkdir, stat } from 'node:fs/promises';
const out = 'vercel_app/public/assets/brand';
await mkdir(out, { recursive: true });
const io = new NodeIO();
const doc = await io.read('cricket_ball_sports..glb');
const count = () => doc.getRoot().listMeshes().reduce((n,m) => n+m.listPrimitives().reduce((a,p) => a+p.getIndices().getCount()/3,0),0);
const originalTriangles = count();
await MeshoptSimplifier.ready;
await doc.transform(weld());
for (const mesh of doc.getRoot().listMeshes()) {
  // Preserve the leather sphere silhouette; simplify the dense stitch loops.
  if (mesh.getName().startsWith('Cylinder')) {
    for (const p of mesh.listPrimitives()) simplifyPrimitive(p, {simplifier: MeshoptSimplifier, ratio: .16, error: .002});
  }
}
await doc.transform(dedup(), prune());
await io.write(`${out}/cricket-ball.glb`, doc);
await sharp('SAC_Primary_Logo_White.png').resize(512,512,{fit:'inside',withoutEnlargement:true}).webp({quality:95,alphaQuality:100}).toFile(`${out}/sac-logo.webp`);
const metrics = { originalBytes: (await stat('cricket_ball_sports..glb')).size, optimizedBytes: (await stat(`${out}/cricket-ball.glb`)).size, originalTriangles, optimizedTriangles: count() };
await writeFile(`${out}/optimization.json`, JSON.stringify(metrics,null,2)+'\n');
await writeFile(`${out}/CREDITS.txt`, `Cricket Ball (Sports). — Rohit Pawar\nhttps://sketchfab.com/3d-models/cricket-ball-sports-b13a0d69d6ca48d4b125de2cc2e7f940\nCC BY 4.0: https://creativecommons.org/licenses/by/4.0/\nAdaptation: stitch geometry simplified for the website; SAC logo projected onto the leather.\nSAC logo supplied by the site owner.\n`);
await build({entryPoints:['vercel_app/frontend/brand-ball.js'],outfile:`${out}/brand-ball.js`,bundle:true,minify:true,format:'esm',target:['es2022'],legalComments:'linked'});
console.log(metrics);
