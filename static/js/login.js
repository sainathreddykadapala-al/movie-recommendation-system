/**
 * CineMatch AI - 3D Cinema Movie Scene (Three.js)
 * 
 * Features:
 * - 3D Metallic Golden Film Reel with rotating spool, spoke windows, and curving film ribbon
 * - 3D Director's Clapperboard with chalk markings and angled striped clapper stick
 * - Volumetric Projector Light Beam with additive cyan glow
 * - Cinematic floating dust motes / light particles
 * - Interactive mouse parallax camera tracking
 * - Preserves complete login form functionality and responsive scaling
 */

document.addEventListener('DOMContentLoaded', () => {
    initThreeCinemaScene();
    initLoginForm();
});

// ==========================================
// 1. THREE.JS 3D CINEMA STAGE
// ==========================================
let scene, camera, renderer;
let cinemaStageGroup, filmReelGroup, filmReelSpinNode, clapperboardGroup;
let projectorBeamGroup, particlesGeometry, particlesMesh;
let mouseX = 0, mouseY = 0;
let clock;

function initThreeCinemaScene() {
    const canvas = document.getElementById('threeCanvas');
    if (!canvas) return;

    clock = new THREE.Clock();

    // 1. Scene setup
    scene = new THREE.Scene();

    // 2. Camera setup
    camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.1, 100);
    camera.position.set(0, 0.5, 10.5);

    // 3. WebGL Renderer with transparency & high pixel ratio
    renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, alpha: true });
    renderer.setClearColor(0x000000, 0);
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    // 4. Cinematic Stage Lighting
    const ambientLight = new THREE.AmbientLight(0x0f172a, 1.4);
    scene.add(ambientLight);

    // Golden Key Spotlight
    const keyLight = new THREE.DirectionalLight(0xfff5ea, 2.2);
    keyLight.position.set(4, 7, 6);
    keyLight.castShadow = true;
    scene.add(keyLight);

    // Cyan Electric Rim Light
    const cyanRimLight = new THREE.PointLight(0x00f0ff, 4.2, 22);
    cyanRimLight.position.set(-7, 2, 4);
    scene.add(cyanRimLight);

    // Deep Magenta / Purple Fill Light for cinematic dual-tonality
    const magentaFillLight = new THREE.PointLight(0xa855f7, 2.2, 18);
    magentaFillLight.position.set(2, -3, 3);
    scene.add(magentaFillLight);

    // Overhead Spotlight
    const stageSpot = new THREE.SpotLight(0x00f0ff, 2.0, 16, Math.PI / 4, 0.5, 1);
    stageSpot.position.set(-3.5, 7, 2);
    stageSpot.target.position.set(-3.5, 0, 0);
    scene.add(stageSpot);
    scene.add(stageSpot.target);

    // 5. Construct 3D Cinema Props Group
    cinemaStageGroup = new THREE.Group();
    updateStagePosition();
    scene.add(cinemaStageGroup);

    // Add Film Reel, Clapperboard, Projector Beam, and Floating Particles
    create3DFilmReel();
    create3DClapperboard();
    createProjectorBeam();
    createAtmosphericParticles();

    // 6. Event Listeners
    window.addEventListener('resize', onWindowResize);
    window.addEventListener('mousemove', onMouseMove);

    // Start Animation Loop
    animate();
}

/**
 * Update 3D Stage Position based on viewport width
 * Ensures props are prominently displayed on desktop and gracefully shifted on smaller screens.
 */
function updateStagePosition() {
    if (!cinemaStageGroup) return;
    const width = window.innerWidth;
    if (width >= 1200) {
        cinemaStageGroup.position.set(-3.6, 0.2, 0);
        cinemaStageGroup.scale.set(1.0, 1.0, 1.0);
        cinemaStageGroup.visible = true;
    } else if (width >= 992) {
        cinemaStageGroup.position.set(-2.8, 0.1, -0.5);
        cinemaStageGroup.scale.set(0.85, 0.85, 0.85);
        cinemaStageGroup.visible = true;
    } else if (width >= 768) {
        cinemaStageGroup.position.set(-1.8, 1.2, -2.5);
        cinemaStageGroup.scale.set(0.65, 0.65, 0.65);
        cinemaStageGroup.visible = true;
    } else {
        // Mobile screens: subtle background presence
        cinemaStageGroup.position.set(0, 1.8, -4.0);
        cinemaStageGroup.scale.set(0.5, 0.5, 0.5);
        cinemaStageGroup.visible = true;
    }
}

/**
 * 3D Golden Film Reel Construction
 */
function create3DFilmReel() {
    filmReelGroup = new THREE.Group();
    filmReelGroup.position.set(-0.4, 0.6, 0.4);
    filmReelGroup.rotation.set(0.2, -0.32, 0.08);

    // Spinning container node
    filmReelSpinNode = new THREE.Group();
    filmReelGroup.add(filmReelSpinNode);

    // Materials
    const goldMaterial = new THREE.MeshStandardMaterial({
        color: 0xd4af37,
        metalness: 0.88,
        roughness: 0.24,
        emissive: 0x1f1704,
        emissiveIntensity: 0.2
    });

    const innerHubMaterial = new THREE.MeshStandardMaterial({
        color: 0x334155,
        metalness: 0.9,
        roughness: 0.3
    });

    const filmStockMaterial = new THREE.MeshStandardMaterial({
        color: 0x140e0b,
        roughness: 0.35,
        metalness: 0.15
    });

    const windowHoleMaterial = new THREE.MeshStandardMaterial({
        color: 0x05070e,
        metalness: 0.5,
        roughness: 0.5
    });

    const flangeRadius = 2.0;
    const flangeThickness = 0.04;
    const reelGap = 0.45;

    // Front Flange
    const frontFlangeGeom = new THREE.CylinderGeometry(flangeRadius, flangeRadius, flangeThickness, 48);
    const frontFlange = new THREE.Mesh(frontFlangeGeom, goldMaterial);
    frontFlange.position.y = reelGap / 2;
    filmReelSpinNode.add(frontFlange);

    // Back Flange
    const backFlangeGeom = new THREE.CylinderGeometry(flangeRadius, flangeRadius, flangeThickness, 48);
    const backFlange = new THREE.Mesh(backFlangeGeom, goldMaterial);
    backFlange.position.y = -reelGap / 2;
    filmReelSpinNode.add(backFlange);

    // Outer Rims for extra depth
    const outerRimGeom = new THREE.TorusGeometry(flangeRadius, 0.05, 16, 48);
    const frontRim = new THREE.Mesh(outerRimGeom, goldMaterial);
    frontRim.rotation.x = Math.PI / 2;
    frontRim.position.y = reelGap / 2 + 0.02;
    filmReelSpinNode.add(frontRim);

    const backRim = new THREE.Mesh(outerRimGeom, goldMaterial);
    backRim.rotation.x = Math.PI / 2;
    backRim.position.y = -reelGap / 2 - 0.02;
    filmReelSpinNode.add(backRim);

    // Central Spindle Hub
    const hubGeom = new THREE.CylinderGeometry(0.55, 0.55, reelGap + 0.1, 32);
    const hubMesh = new THREE.Mesh(hubGeom, innerHubMaterial);
    filmReelSpinNode.add(hubMesh);

    // Wound Film Roll
    const filmRollGeom = new THREE.CylinderGeometry(1.48, 1.48, reelGap - 0.02, 48);
    const filmRollMesh = new THREE.Mesh(filmRollGeom, filmStockMaterial);
    filmReelSpinNode.add(filmRollMesh);

    // 5 Circular Spoke Windows cut into each flange
    const holeRadius = 0.38;
    const holeDistance = 1.15;
    const holeGeom = new THREE.CylinderGeometry(holeRadius, holeRadius, flangeThickness * 1.5, 24);

    for (let i = 0; i < 5; i++) {
        const angle = i * (Math.PI * 2 / 5);
        const hx = Math.cos(angle) * holeDistance;
        const hz = Math.sin(angle) * holeDistance;

        // Front holes
        const frontHole = new THREE.Mesh(holeGeom, windowHoleMaterial);
        frontHole.position.set(hx, reelGap / 2, hz);
        filmReelSpinNode.add(frontHole);

        // Back holes
        const backHole = new THREE.Mesh(holeGeom, windowHoleMaterial);
        backHole.position.set(hx, -reelGap / 2, hz);
        filmReelSpinNode.add(backHole);
    }

    // Curving Loose Film Ribbon Tail flowing downwards
    createCurvingFilmRibbon(filmReelGroup);

    cinemaStageGroup.add(filmReelGroup);
}

/**
 * Creates an unspooling loose film ribbon curving gently off the reel
 */
function createCurvingFilmRibbon(parentGroup) {
    const curvePoints = [
        new THREE.Vector3(1.3, -0.1, 0),
        new THREE.Vector3(1.7, -0.6, 0.3),
        new THREE.Vector3(1.5, -1.3, 0.5),
        new THREE.Vector3(0.9, -1.9, 0.7),
        new THREE.Vector3(0.3, -2.4, 0.9)
    ];

    const curve = new THREE.CatmullRomCurve3(curvePoints);
    const ribbonGeom = new THREE.TubeGeometry(curve, 28, 0.16, 8, false);
    const ribbonMaterial = new THREE.MeshStandardMaterial({
        color: 0x0f172a,
        roughness: 0.3,
        metalness: 0.2,
        emissive: 0x00f0ff,
        emissiveIntensity: 0.08
    });

    const ribbonMesh = new THREE.Mesh(ribbonGeom, ribbonMaterial);
    ribbonMesh.scale.set(1, 0.15, 1); // Flatten into a wide film strip
    parentGroup.add(ribbonMesh);
}

/**
 * 3D Director's Clapperboard Construction
 */
function create3DClapperboard() {
    clapperboardGroup = new THREE.Group();
    clapperboardGroup.position.set(1.5, -1.0, 0.9);
    clapperboardGroup.rotation.set(0.12, -0.32, -0.06);

    const slateWidth = 2.4;
    const slateHeight = 1.5;
    const slateDepth = 0.08;
    const stickHeight = 0.28;

    // 1. Main Slate Body with Chalk Markings
    const slateTexture = generateClapperSlateTexture();
    const slateMaterial = new THREE.MeshStandardMaterial({
        map: slateTexture,
        roughness: 0.65,
        metalness: 0.15
    });

    const bodyMatArray = [
        new THREE.MeshStandardMaterial({ color: 0x090d16, roughness: 0.5 }), // right
        new THREE.MeshStandardMaterial({ color: 0x090d16, roughness: 0.5 }), // left
        new THREE.MeshStandardMaterial({ color: 0x090d16, roughness: 0.5 }), // top
        new THREE.MeshStandardMaterial({ color: 0x090d16, roughness: 0.5 }), // bottom
        slateMaterial,                                                       // front (chalkboard face)
        new THREE.MeshStandardMaterial({ color: 0x090d16, roughness: 0.5 })  // back
    ];

    const slateGeom = new THREE.BoxGeometry(slateWidth, slateHeight, slateDepth);
    const slateMesh = new THREE.Mesh(slateGeom, bodyMatArray);
    slateMesh.position.y = -slateHeight / 2;
    clapperboardGroup.add(slateMesh);

    // 2. Clapper Sticks (Black & White / Cyan Diagonal Hazard Stripes)
    const stripesTexture = generateStripesTexture();
    const stickMaterial = new THREE.MeshStandardMaterial({
        map: stripesTexture,
        roughness: 0.4,
        metalness: 0.2
    });

    // Lower Stationary Stick (flush with top of slate)
    const lowerStickGeom = new THREE.BoxGeometry(slateWidth, stickHeight, slateDepth * 1.15);
    const lowerStickMesh = new THREE.Mesh(lowerStickGeom, stickMaterial);
    lowerStickMesh.position.set(0, stickHeight / 2, 0);
    clapperboardGroup.add(lowerStickMesh);

    // Upper Hinged Clapper Stick (angled up at ~22 degrees)
    const upperStickPivot = new THREE.Group();
    upperStickPivot.position.set(-slateWidth / 2, stickHeight, 0); // pivot at left hinge
    clapperboardGroup.add(upperStickPivot);

    const upperStickGeom = new THREE.BoxGeometry(slateWidth, stickHeight, slateDepth * 1.15);
    const upperStickMesh = new THREE.Mesh(upperStickGeom, stickMaterial);
    upperStickMesh.position.set(slateWidth / 2, stickHeight / 2, 0);
    upperStickPivot.add(upperStickMesh);

    // Set open angle
    upperStickPivot.rotation.z = 0.38; // ~22 degrees open

    // Hinge Pin / Screw
    const hingePinGeom = new THREE.CylinderGeometry(0.08, 0.08, slateDepth * 1.6, 16);
    const hingePinMat = new THREE.MeshStandardMaterial({ color: 0xd4af37, metalness: 0.9, roughness: 0.2 });
    const hingePin = new THREE.Mesh(hingePinGeom, hingePinMat);
    hingePin.rotation.x = Math.PI / 2;
    upperStickPivot.add(hingePin);

    cinemaStageGroup.add(clapperboardGroup);
}

/**
 * Generates Procedural 2D Canvas Texture for Clapperboard Markings
 */
function generateClapperSlateTexture() {
    const canvas = document.createElement('canvas');
    canvas.width = 512;
    canvas.height = 320;
    const ctx = canvas.getContext('2d');

    // Slate Background (Dark Slate)
    ctx.fillStyle = '#090d16';
    ctx.fillRect(0, 0, 512, 320);

    // Border line
    ctx.strokeStyle = 'rgba(0, 240, 255, 0.4)';
    ctx.lineWidth = 4;
    ctx.strokeRect(12, 12, 488, 296);

    // Title Header
    ctx.fillStyle = '#00f0ff';
    ctx.font = 'bold 32px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('CINEMATCH AI', 256, 54);

    // Horizontal divider
    ctx.strokeStyle = 'rgba(0, 240, 255, 0.6)';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(20, 72);
    ctx.lineTo(492, 72);
    ctx.stroke();

    // Production Line
    ctx.fillStyle = '#94a3b8';
    ctx.font = '14px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('PRODUCTION', 30, 100);
    ctx.fillStyle = '#f8fafc';
    ctx.font = 'bold 19px sans-serif';
    ctx.fillText('MOVIE RECOMMENDATION SYSTEM', 30, 126);

    // Scene / Take Grid lines
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.3)';
    ctx.beginPath();
    ctx.moveTo(20, 146);
    ctx.lineTo(492, 146);
    ctx.moveTo(256, 146);
    ctx.lineTo(256, 236);
    ctx.moveTo(20, 236);
    ctx.lineTo(492, 236);
    ctx.stroke();

    // SCENE Box
    ctx.fillStyle = '#94a3b8';
    ctx.font = '13px sans-serif';
    ctx.fillText('SCENE', 30, 172);
    ctx.fillStyle = '#00f0ff';
    ctx.font = 'bold 40px monospace';
    ctx.fillText('01', 30, 218);

    // TAKE Box
    ctx.fillStyle = '#94a3b8';
    ctx.font = '13px sans-serif';
    ctx.fillText('TAKE', 276, 172);
    ctx.fillStyle = '#00f0ff';
    ctx.font = 'bold 40px monospace';
    ctx.fillText('01', 276, 218);

    // DIRECTOR & DATE Bottom Bar
    ctx.fillStyle = '#94a3b8';
    ctx.font = '13px sans-serif';
    ctx.fillText('DIRECTOR: AI ENGINE', 30, 274);
    ctx.fillText('DATE: 2026', 360, 274);

    const texture = new THREE.CanvasTexture(canvas);
    texture.anisotropy = 4;
    return texture;
}

/**
 * Generates Procedural Alternating Diagonal Hazard Stripes Texture
 */
function generateStripesTexture() {
    const canvas = document.createElement('canvas');
    canvas.width = 512;
    canvas.height = 64;
    const ctx = canvas.getContext('2d');

    // Base dark background
    ctx.fillStyle = '#090d16';
    ctx.fillRect(0, 0, 512, 64);

    // Alternating white/cyan stripes
    ctx.fillStyle = '#f8fafc';
    const stripeW = 44;
    for (let x = -80; x < 600; x += stripeW * 2) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x + stripeW, 0);
        ctx.lineTo(x + stripeW - 24, 64);
        ctx.lineTo(x - 24, 64);
        ctx.closePath();
        ctx.fill();
    }

    const texture = new THREE.CanvasTexture(canvas);
    texture.wrapS = THREE.RepeatWrapping;
    texture.wrapT = THREE.RepeatWrapping;
    return texture;
}

/**
 * Volumetric Cinema Projector Light Cone
 */
function createProjectorBeam() {
    projectorBeamGroup = new THREE.Group();
    projectorBeamGroup.position.set(-6.5, 4.8, -1.0);
    projectorBeamGroup.rotation.set(0.42, 0.25, -0.65);

    // Open-ended glowing cone
    const coneGeom = new THREE.ConeGeometry(3.6, 12, 32, 1, true);
    const coneMat = new THREE.MeshBasicMaterial({
        color: 0x00f0ff,
        transparent: true,
        opacity: 0.075,
        side: THREE.DoubleSide,
        depthWrite: false,
        blending: THREE.AdditiveBlending
    });

    const coneMesh = new THREE.Mesh(coneGeom, coneMat);
    coneMesh.position.y = -6;
    projectorBeamGroup.add(coneMesh);

    // Glowing Projector Lens Mesh
    const lensGeom = new THREE.SphereGeometry(0.35, 16, 16);
    const lensMat = new THREE.MeshBasicMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 0.85
    });
    const lensMesh = new THREE.Mesh(lensGeom, lensMat);
    projectorBeamGroup.add(lensMesh);

    cinemaStageGroup.add(projectorBeamGroup);
}

/**
 * Cinematic Floating Dust Particles / Light Motes
 */
function createAtmosphericParticles() {
    const particleCount = 220;
    particlesGeometry = new THREE.BufferGeometry();
    const positions = new Float32Array(particleCount * 3);
    const velocities = new Float32Array(particleCount);

    for (let i = 0; i < particleCount; i++) {
        positions[i * 3] = (Math.random() - 0.5) * 12 - 2;   // x spread across stage
        positions[i * 3 + 1] = (Math.random() - 0.5) * 8;     // y spread
        positions[i * 3 + 2] = (Math.random() - 0.5) * 6 + 1; // z spread
        velocities[i] = 0.2 + Math.random() * 0.4;
    }

    particlesGeometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    particlesGeometry.userData = { velocities: velocities };

    // Canvas particle texture (soft circle)
    const pCanvas = document.createElement('canvas');
    pCanvas.width = 32;
    pCanvas.height = 32;
    const pCtx = pCanvas.getContext('2d');
    const grad = pCtx.createRadialGradient(16, 16, 0, 16, 16, 16);
    grad.addColorStop(0, 'rgba(0, 240, 255, 1)');
    grad.addColorStop(0.5, 'rgba(0, 240, 255, 0.4)');
    grad.addColorStop(1, 'rgba(0, 240, 255, 0)');
    pCtx.fillStyle = grad;
    pCtx.fillRect(0, 0, 32, 32);

    const pTexture = new THREE.CanvasTexture(pCanvas);

    const particlesMaterial = new THREE.PointsMaterial({
        size: 0.12,
        map: pTexture,
        transparent: true,
        opacity: 0.65,
        blending: THREE.AdditiveBlending,
        depthWrite: false
    });

    particlesMesh = new THREE.Points(particlesGeometry, particlesMaterial);
    scene.add(particlesMesh);
}

/**
 * Render & Animation Loop
 */
function animate() {
    requestAnimationFrame(animate);

    const delta = clock.getDelta();
    const elapsed = clock.getElapsedTime();

    // 1. Continuous axial spin of Golden Film Reel
    if (filmReelSpinNode) {
        filmReelSpinNode.rotation.y += delta * 0.45;
    }

    // 2. Gentle levitation bobbing & rocking of Clapperboard
    if (clapperboardGroup) {
        clapperboardGroup.position.y = -1.0 + Math.sin(elapsed * 1.4) * 0.08;
        clapperboardGroup.rotation.z = -0.06 + Math.sin(elapsed * 1.0) * 0.02;
    }

    // 3. Projector Beam Intensity Pulse
    if (projectorBeamGroup) {
        const pulse = 0.065 + Math.sin(elapsed * 2.5) * 0.015;
        if (projectorBeamGroup.children[0] && projectorBeamGroup.children[0].material) {
            projectorBeamGroup.children[0].material.opacity = pulse;
        }
    }

    // 4. Floating Dust Particles Motes Motion
    if (particlesGeometry) {
        const positions = particlesGeometry.attributes.position.array;
        const velocities = particlesGeometry.userData.velocities;
        for (let i = 0; i < positions.length / 3; i++) {
            positions[i * 3 + 1] += velocities[i] * delta;
            // Reset to bottom if floated above top
            if (positions[i * 3 + 1] > 4.5) {
                positions[i * 3 + 1] = -4.5;
            }
        }
        particlesGeometry.attributes.position.needsUpdate = true;
    }

    // 5. Interactive 3D Mouse Parallax
    const targetCamX = mouseX * 0.7;
    const targetCamY = 0.5 + (-mouseY * 0.4);
    camera.position.x += (targetCamX - camera.position.x) * 0.05;
    camera.position.y += (targetCamY - camera.position.y) * 0.05;
    camera.lookAt(-1.5, 0.2, 0);

    renderer.render(scene, camera);
}

function onMouseMove(e) {
    mouseX = (e.clientX / window.innerWidth) * 2 - 1;
    mouseY = -(e.clientY / window.innerHeight) * 2 + 1;
}

function onWindowResize() {
    if (!camera || !renderer) return;
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
    updateStagePosition();
}

// ==========================================
// 2. LOGIN FORM INTERACTIVITY & VALIDATION
// ==========================================
function initLoginForm() {
    // 1. Password Visibility Toggle
    const toggleBtn = document.getElementById('togglePasswordBtn');
    const pwdInput = document.getElementById('password');
    const toggleIcon = document.getElementById('togglePasswordIcon');

    if (toggleBtn && pwdInput && toggleIcon) {
        toggleBtn.addEventListener('click', () => {
            if (pwdInput.type === 'password') {
                pwdInput.type = 'text';
                toggleIcon.classList.replace('fa-eye', 'fa-eye-slash');
            } else {
                pwdInput.type = 'password';
                toggleIcon.classList.replace('fa-eye-slash', 'fa-eye');
            }
        });
    }

    // 2. Form Submission Loading Spinner
    const loginForm = document.getElementById('loginForm');
    const submitBtn = document.getElementById('submitBtn');

    if (loginForm && submitBtn) {
        loginForm.addEventListener('submit', (e) => {
            if (!loginForm.checkValidity()) {
                loginForm.classList.add('was-validated');
                return;
            }

            // Disable button and show spinner
            submitBtn.disabled = true;
            submitBtn.innerHTML = `
                <span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>
                <span>Authenticating...</span>
            `;
        });
    }
}
