export default {
  build(THREE, ctx) {
    const { scene, assets, anim } = ctx;
    scene.add(assets.root);
    scene.background = new THREE.Color(0xbfd6ea);
    scene.environment = assets.envTex;
    scene.environmentIntensity = 0.35;
    scene.add(new THREE.HemisphereLight(0xf4f8ff, 0xa8b0a0, 0.55));
    const sun = new THREE.DirectionalLight(0xfff2df, 1.5);
    sun.position.set(-180, 320, 220);
    scene.add(sun);
    const cam = new THREE.PerspectiveCamera(42, ctx.aspect, 1, 4000);
    const views = [
      { p: [-240, 120, 150], t: [-25, 8, 0], e: 0.85 },   // 0 hero barat-daya
      { p: [-165, 120, 185], t: [-55, 4, 45], e: 0.85 },  // 1 parkiran depan
      { p: [-70, 105, -220], t: [-45, 10, -35], e: 0.85 },// 2 hotel utara
      { p: [-45, 32, 58], t: [-6, 28, 15], e: 0.62 },     // 3 mahkota
      { p: [10, 330, 160], t: [-25, 0, -10], e: 0.85 },   // 4 survey atas
      { p: [-95, 55, 40], t: [-280, 8, -55], e: 0.85 },   // 5 detos margonda
      { p: [-145, 38, 6], t: [-45, 10, 6], e: 0.85 },     // 6 lobby utama mahkota
      { p: [160, 70, 120], t: [55, 10, 60], e: 0.85 },    // 7 extension lobby belakang
      { p: [-135, 55, -90], t: [-40, 10, -30], e: 0.85 }, // 8 plaza depan
    ];
    anim.onUpdate((t) => {
      const v = views[Math.min(views.length - 1, Math.max(0, Math.round(t)))];
      cam.position.set(...v.p);
      cam.lookAt(new THREE.Vector3(...v.t));
      cam.updateMatrixWorld(true);
      ctx.renderer.toneMappingExposure = v.e;
    });
    return { cam };
  },
};
