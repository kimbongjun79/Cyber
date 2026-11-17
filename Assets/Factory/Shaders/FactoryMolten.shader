// Opaque emissive molten surface: two scrolling samples of a greyscale heat texture mapped onto a dark → hot HDR ramp. Unlit, fog-aware.
Shader "Factory/Molten"
{
    Properties
    {
        _MainTex ("Heat noise", 2D) = "white" {}
        [HDR] _Hot ("Hot color", Color) = (4, 1.2, 0.1, 1)
        _Dark ("Crust color", Color) = (0.08, 0.01, 0, 1)
        _Scroll ("UV scroll (xy per second)", Vector) = (0.01, 0.006, 0, 0)
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Name "Molten"
            Tags { "LightMode" = "UniversalForward" }

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_MainTex);
            SAMPLER(sampler_MainTex);

            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                half4 _Hot;
                half4 _Dark;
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
                float fogCoord : TEXCOORD1;
            };

            Varyings vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs p = GetVertexPositionInputs(input.positionOS.xyz);
                output.positionCS = p.positionCS;
                output.uv = TRANSFORM_TEX(input.uv, _MainTex);
                output.fogCoord = ComputeFogFactor(p.positionCS.z);
                return output;
            }

            half4 frag(Varyings input) : SV_Target
            {
                float2 flow = _Scroll.xy * _Time.y;
                half a = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, input.uv + flow).r;
                half b = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, input.uv * 1.7 - flow * 0.6 + 0.37).r;
                half heat = saturate(a * b * 2.4 + a * 0.2);
                half3 color = lerp(_Dark.rgb, _Hot.rgb, heat * heat);
                color = MixFog(color, input.fogCoord);
                return half4(color, 1.0);
            }
            ENDHLSL
        }
    }
}
