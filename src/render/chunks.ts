// A three.js beépített shadereinek átírása: egy nap, két árnyékkaszkád (közeli + távoli), a világ-shaderekkel közösen.
import * as THREE from 'three';
let done = false;
export function patchShaderChunks() {
  if (done) return; done = true; const C = THREE.ShaderChunk as any;
  C.shadowmap_pars_fragment = C.shadowmap_pars_fragment.replace(/#endif\s*$/, '') + /* glsl */ `
  #if NUM_DIR_LIGHT_SHADOWS > 0 && defined( SHADOWMAP_TYPE_PCF )
  float sh4( sampler2DShadow m, vec3 c, float b, vec2 sz, float r ){
    #ifdef USE_REVERSED_DEPTH_BUFFER
      c.z -= b; if ( c.z <= 0.0 ) return 1.0;
    #else
      c.z += b; if ( c.z >= 1.0 ) return 1.0;
    #endif
    vec2 t = r / sz; return ( texture( m, vec3( c.xy + vec2( -.94, -.34 ) * t, c.z ) ) + texture( m, vec3( c.xy + vec2( .34, -.94 ) * t, c.z ) ) + texture( m, vec3( c.xy + vec2( .94, .34 ) * t, c.z ) ) + texture( m, vec3( c.xy + vec2( -.34, .94 ) * t, c.z ) ) ) * .25; }
  float sunShadow2(){
    vec3 a = vDirectionalShadowCoord[ 0 ].xyz; vec2 d = abs( a.xy - .5 ); float m = max( d.x, d.y ); float s = 1.0;
    if ( m < .492 ) s = sh4( directionalShadowMap[ 0 ], a, directionalLightShadows[ 0 ].shadowBias, directionalLightShadows[ 0 ].shadowMapSize, directionalLightShadows[ 0 ].shadowRadius );
    #if NUM_DIR_LIGHT_SHADOWS > 1
    if ( m > .44 ) { vec3 b = vDirectionalShadowCoord[ 1 ].xyz; vec2 e = abs( b.xy - .5 ); float q = max( e.x, e.y ); float f = 1.0; if ( q < .496 ) f = mix( sh4( directionalShadowMap[ 1 ], b, directionalLightShadows[ 1 ].shadowBias, directionalLightShadows[ 1 ].shadowMapSize, directionalLightShadows[ 1 ].shadowRadius ), 1.0, smoothstep( .42, .496, q ) ); s = mix( s, f, smoothstep( .44, .492, m ) ); }
    #endif
    return mix( 1.0, s, directionalLightShadows[ 0 ].shadowIntensity ); }
  #endif
#endif
`;
  const L: string = C.lights_fragment_begin, i0 = L.indexOf('#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )'), i1 = L.indexOf('#if ( NUM_RECT_AREA_LIGHTS > 0 )');
  if (i0 < 0 || i1 < 0) throw new Error('three.js fényshader szerkezete megváltozott');
  C.lights_fragment_begin = L.slice(0, i0) + /* glsl */ `
#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )
  { DirectionalLight directionalLight = directionalLights[ 0 ]; getDirectionalLightInfo( directionalLight, directLight );
  #if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
    directLight.color *= receiveShadow ? sunShadow2() : 1.0;
  #endif
  RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight ); }
#endif
` + L.slice(i1);
}
