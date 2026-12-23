// Build-time SVG effects only. The website loads the resulting WebP.
import sharp from 'sharp';
import {writeFile} from 'node:fs/promises';
const source = `<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="1080" viewBox="0 0 1440 1080">
<defs>
 <filter id="dust"><feTurbulence type="fractalNoise" baseFrequency=".012 .022" numOctaves="4" seed="31"/><feColorMatrix type="saturate" values="0"/></filter>
 <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".65" numOctaves="2" seed="7"/><feColorMatrix type="saturate" values="0"/></filter>
 <filter id="soft"><feGaussianBlur stdDeviation="14"/></filter>
 <radialGradient id="glare" cx=".38" cy=".08" r=".65"><stop stop-color="#fff3d6" stop-opacity=".13"/><stop offset=".55" stop-color="#eee9db" stop-opacity=".025"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
 <radialGradient id="edge"><stop offset=".4" stop-opacity="0"/><stop offset="1" stop-opacity=".4"/></radialGradient>
</defs>
<path fill="#141716" d="M0 0h1440v1080H0z"/>
<path filter="url(#dust)" opacity=".19" d="M0 0h1440v1080H0z"/>
<g fill="none" stroke="#d4d1c5" stroke-linecap="round" filter="url(#soft)" opacity=".07">
 <path stroke-width="46" d="M80 300Q430 120 1000 330M200 430Q650 220 1250 420M110 830Q420 630 1010 740"/>
 <path stroke-width="25" d="M300 160Q100 470 330 690M1150 180Q960 480 1230 800"/>
</g>
<path filter="url(#grain)" opacity=".075" d="M0 0h1440v1080H0z"/>
<path fill="url(#glare)" d="M0 0h1440v1080H0z"/>
<path fill="url(#edge)" d="M0 0h1440v1080H0z"/>
</svg>`;
await writeFile(new URL('./chalkboard-source.svg', import.meta.url), source);
const result = await sharp(Buffer.from(source)).webp({quality:87}).toFile(new URL('../vercel_app/public/assets/chalkboard-baked.webp', import.meta.url).pathname);
console.log(result);
