import {
  WebGLRenderer, Scene, PerspectiveCamera, Group, Box3, Vector3, Matrix4, Euler, Quaternion,
  Mesh, MeshStandardMaterial, TextureLoader, HemisphereLight, DirectionalLight,
  SRGBColorSpace, ACESFilmicToneMapping,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DecalGeometry } from 'three/addons/geometries/DecalGeometry.js';

// Prepare behind the intro; render/animate only while the masthead is visible.
export async function mountBrandBall(host) {
  let renderer;
  let frame = 0;
  let visible = true;
  let disposed = false;
  let lastTime = 0;
  let drawnAt = 0;
  let returningToStart = false;
  let returnElapsed = 0;
  const returnPause = .15;
  const returnDuration = .55;
  const dragStartOrientation = new Quaternion();
  const returnStartOrientation = new Quaternion();
  const returnTargetOrientation = new Quaternion();
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let pointer = null;
  let pointerX = 0;
  let pointerY = 0;
  const step = new Quaternion();
  const yawAxis = new Vector3(0,1,0);
  const introActive = () => document.body.classList.contains('intro-active');
  const scene = new Scene();
  const ball = new Group();
  scene.add(ball);
  const camera = new PerspectiveCamera(32, 1, .1, 20);
  camera.position.set(0, 0, 4.4);
  const assets = '/assets/brand/';
  const materials = new Set();
  const textures = new Set();
  let observer, resizeObserver, introObserver;
  function dispose() {
    if (disposed) return;
    disposed = true;
    cancelAnimationFrame(frame);
    observer?.disconnect(); resizeObserver?.disconnect(); introObserver?.disconnect();
    host.removeEventListener('pointerdown', pointerDown);
    host.removeEventListener('pointermove', pointerMove);
    host.removeEventListener('pointerup', pointerEnd);
    host.removeEventListener('pointercancel', pointerEnd);
    host.removeEventListener('lostpointercapture', pointerEnd);
    host.removeEventListener('keydown', keyRotate);
    document.removeEventListener('visibilitychange', sync);
    reduced.removeEventListener('change', sync);
    window.removeEventListener('pagehide', onPageHide);
    scene.traverse(o => o.geometry?.dispose());
    materials.forEach(m => m.dispose()); textures.forEach(t => t.dispose());
    renderer?.dispose(); renderer?.domElement.remove();
    host.classList.remove('is-ready');
  }
  function onPageHide(event) { if (!event.persisted) dispose(); }
  function draw() { if (!disposed) renderer.render(scene, camera); }
  function tick(now) {
    if (disposed) return;
    frame = requestAnimationFrame(tick);
    if (now - drawnAt < 1000 / 30) return; // Small decorative canvas: cap at 30 fps.
    const elapsed = lastTime ? Math.min((now-lastTime)/1000, .1) : 0;
    if (returningToStart) {
      returnElapsed += elapsed;
      const progress = Math.min(Math.max((returnElapsed - returnPause) / returnDuration, 0), 1);
      const eased = progress * progress * (3 - 2 * progress);
      ball.quaternion.slerpQuaternions(returnStartOrientation, returnTargetOrientation, eased);
      if (progress === 1) returningToStart = false;
    } else {
      ball.quaternion.premultiply(step.setFromAxisAngle(yawAxis, elapsed * Math.PI * 2 / 8));
    }
    lastTime = drawnAt = now;
    draw();
  }
  function sync() {
    cancelAnimationFrame(frame); frame = 0; lastTime = 0; drawnAt = 0;
    if (disposed || document.hidden || !visible || introActive()) return;
    draw();
    if (!reduced.matches && pointer === null) frame = requestAnimationFrame(tick);
  }
  function pointerDown(event) {
    if (pointer !== null || (event.pointerType === 'mouse' && event.button !== 0)) return;
    if (!returningToStart) dragStartOrientation.copy(ball.quaternion);
    pointer = event.pointerId; pointerX = event.clientX; pointerY = event.clientY;
    host.setPointerCapture(pointer); host.classList.add('is-dragging');
    event.preventDefault(); sync();
  }
  function pointerMove(event) {
    if (event.pointerId !== pointer) return;
    const scale = Math.PI / Math.max(58, host.clientWidth);
    step.setFromEuler(new Euler((event.clientY-pointerY)*scale,(event.clientX-pointerX)*scale,0,'YXZ'));
    ball.quaternion.premultiply(step).normalize();
    pointerX = event.clientX; pointerY = event.clientY; draw();
  }
  function pointerEnd(event) {
    if (event.pointerId !== pointer) return;
    const id = pointer; pointer = null;
    const hasReturnTarget = returningToStart;
    if (host.hasPointerCapture(id)) host.releasePointerCapture(id);
    host.classList.remove('is-dragging');
    if (reduced.matches) {
      ball.quaternion.copy(hasReturnTarget ? returnTargetOrientation : dragStartOrientation);
      returningToStart = false;
    } else {
      returnStartOrientation.copy(ball.quaternion);
      if (!hasReturnTarget) returnTargetOrientation.copy(dragStartOrientation);
      returnElapsed = 0;
      returningToStart = true;
    }
    sync();
  }
  function keyRotate(event) {
    const angles = {ArrowLeft:[0,-.2],ArrowRight:[0,.2],ArrowUp:[-.2,0],ArrowDown:[.2,0]};
    if (!angles[event.key]) return;
    event.preventDefault();
    const [x,y] = angles[event.key];
    ball.quaternion.premultiply(step.setFromEuler(new Euler(x,y,0,'YXZ'))).normalize(); draw();
  }
  try {
    renderer = new WebGLRenderer({alpha:true, antialias:true, powerPreference:'low-power', preserveDrawingBuffer:false});
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
    renderer.outputColorSpace = SRGBColorSpace;
    renderer.toneMapping = ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    renderer.setClearColor(0x000000, 0);
    renderer.domElement.setAttribute('aria-hidden','true');
    renderer.domElement.addEventListener('webglcontextlost', event => {
      event.preventDefault(); dispose(); // Never replace the ball with the old flat logo.
    }, {once:true});
    const [gltf, logo] = await Promise.all([
      new GLTFLoader().loadAsync(`${assets}cricket-ball.glb`),
      new TextureLoader().loadAsync(`${assets}sac-logo.webp`),
    ]);
    logo.colorSpace = SRGBColorSpace;
    logo.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
    textures.add(logo);
    gltf.scene.updateMatrixWorld(true);
    let leather;
    gltf.scene.traverse(o => { if (o.isMesh && o.name.startsWith('Sphere')) leather = o; });
    if (!leather) throw new Error('The ball has no leather mesh.');
    // Bake the authoring hierarchy into the sphere's own coordinates. This keeps
    // the real stitched GLB and its texture, with a stable, centered spin axis.
    const local = leather.matrixWorld.clone().invert();
    // The reference shows the opposite leather face, with the seam sweeping
    // diagonally underneath the mark instead of running vertically beside it.
    const seamNormal = new Vector3(-.40,.82,.32).normalize();
    const orientation = new Quaternion().setFromUnitVectors(new Vector3(0,1,0),seamNormal);
    orientation.multiply(new Quaternion().setFromAxisAngle(new Vector3(0,1,0),Math.PI));
    const orient = new Matrix4().makeRotationFromQuaternion(orientation);
    let surface;
    gltf.scene.traverse(o => {
      if (!o.isMesh) return;
      const geometry = o.geometry.clone();
      geometry.applyMatrix4(new Matrix4().multiplyMatrices(orient, new Matrix4().multiplyMatrices(local,o.matrixWorld)));
      const material = o.material.clone();
      material.roughness = o === leather ? .48 : .72;
      material.metalness = 0;
      materials.add(material);
      if (material.map) {
        material.map.colorSpace = SRGBColorSpace;
        material.map.anisotropy = Math.min(4,renderer.capabilities.getMaxAnisotropy());
        textures.add(material.map);
      }
      const mesh = new Mesh(geometry,material);
      ball.add(mesh);
      if (o === leather) surface = mesh;
    });
    // Keep the curved mark above the seam, with its orange detail nearly touching the stitches.
    const bounds = new Box3().setFromObject(surface);
    const radius = bounds.getSize(new Vector3()).x / 2;
    const decalMaterial = new MeshStandardMaterial({
      map:logo, transparent:true, depthWrite:false, polygonOffset:true,
      polygonOffsetFactor:-4, roughness:.55, metalness:0,
    });
    materials.add(decalMaterial);
    ball.updateMatrixWorld(true);
    const logoNormal = new Vector3(-.24,.20,.95).normalize();
    const seamTangent = new Vector3().crossVectors(seamNormal,logoNormal).normalize();
    logoNormal.applyAxisAngle(seamTangent,.025);
    seamTangent.crossVectors(seamNormal,logoNormal).normalize();
    const logoUp = new Vector3().crossVectors(logoNormal,seamTangent).normalize();
    const logoBasis = new Matrix4().makeBasis(seamTangent,logoUp,logoNormal);
    const logoOrientation = new Quaternion().setFromRotationMatrix(logoBasis);
    const decal = new DecalGeometry(surface,logoNormal.clone().multiplyScalar(radius),
      new Euler().setFromQuaternion(logoOrientation),new Vector3(.56,.56,.40));
    ball.add(new Mesh(decal,decalMaterial));
    // Lights only: no shadow maps, post-processing, HDR downloads or continuous
    // physics. At this size the leather/seam shading carries the appearance.
    scene.add(new HemisphereLight(0xfff4e6,0x283449,2.0));
    for (const [color,power,x,y,z] of [[0xfff1df,3,-3,4,5],[0xc7e2ff,1.3,4,1,2],[0xffffff,2,1,3,-3]]) {
      const light = new DirectionalLight(color,power); light.position.set(x,y,z); scene.add(light);
    }
    host.prepend(renderer.domElement);
    function resize() {
      const size = Math.max(1,Math.round(host.getBoundingClientRect().width));
      renderer.setSize(size,size,false); draw();
    }
    resizeObserver = new ResizeObserver(resize); resizeObserver.observe(host); resize();
    observer = new IntersectionObserver(entries => { visible = entries[0].isIntersecting; sync(); });
    observer.observe(host);
    introObserver = new MutationObserver(sync); introObserver.observe(document.body,{attributes:true,attributeFilter:['class']});
    host.addEventListener('pointerdown',pointerDown);
    host.addEventListener('pointermove',pointerMove);
    host.addEventListener('pointerup',pointerEnd);
    host.addEventListener('pointercancel',pointerEnd);
    host.addEventListener('lostpointercapture',pointerEnd);
    host.addEventListener('keydown',keyRotate);
    document.addEventListener('visibilitychange',sync);
    reduced.addEventListener('change',sync);
    window.addEventListener('pagehide',onPageHide);
    host.classList.add('is-ready'); host.dataset.state = 'ready';
    sync();
    // Release the unused imported geometry; the flattened meshes above own copies.
    gltf.scene.traverse(o => { if(o.isMesh) { o.geometry.dispose(); o.material.dispose(); } });
    return dispose;
  } catch(error) {
    dispose(); host.dataset.state = 'unavailable'; host.tabIndex = -1;
    console.warn('The 3D SAC ball is unavailable.',error);
    return () => {};
  }
}
