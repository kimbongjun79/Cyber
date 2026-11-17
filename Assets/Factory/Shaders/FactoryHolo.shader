// Additive hologram / light-cone shader: texture alpha × HDR colour, optional scanlines, flicker and UV scroll. Unlit, fog-aware.
Shader "Factory/Holo"
{
    Properties
    {
        _MainTex ("Texture (alpha = intensity)", 2D) = "white" {}
        [HDR] _Color ("Color", Color) = (1, 1, 1, 1)
        _Scan ("Scanline strength", Range(0, 1)) = 0.3
        _Flicker ("Flicker strength", Range(0, 1)) = 0.1
        _Scroll ("UV scroll (xy per second)", Vector) = (0, 0, 0, 0)
    }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Name "Holo"
            Tags { "LightMode" = "UniversalForward" }
            Blend One One
            ZWrite Off
            Cull Off

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_MainTex);
            SAMPLER(sampler_MainTex);

            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                half4 _Color;
                half _Scan;
                half _Flicker;
                float4 _Scroll;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float2 uv : TEXCOORD0;
                float3 positionWS : TEXCOORD1;
                float fogCoord : TEXCOORD2;
            };

            Varyings vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs p = GetVertexPositionInputs(input.positionOS.xyz);
                output.positionCS = p.positionCS;
                output.positionWS = p.positionWS;
                output.uv = TRANSFORM_TEX(input.uv, _MainTex) + _Scroll.xy * _Time.y;
                output.fogCoord = ComputeFogFactor(p.positionCS.z);
                return output;
            }

            half4 frag(Varyings input) : SV_Target
            {
                half4 tex = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, input.uv);
                half scan = 1.0 - _Scan * (0.5 + 0.5 * sin(input.positionWS.y * 90.0 + _Time.y * 6.0));
                half flicker = 1.0 - _Flicker * step(0.93, frac(sin(floor(_Time.y * 12.0) * 12.9898) * 43758.5453));
                half3 color = tex.rgb * _Color.rgb * tex.a * scan * flicker;
                // Additive: fade toward black (not fog colour) with distance.
                return half4(color * ComputeFogIntensity(input.fogCoord), 1.0);
            }
            ENDHLSL
        }
    }
}
