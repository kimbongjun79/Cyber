using UnityEngine;

namespace CyberFactory
{
    /// <summary>
    /// Renders every part of the map once at load (tiny off-screen target, occlusion culling off) so shaders, pipeline states,
    /// textures and meshes are on the GPU before play starts. Without it the first look into each room costs a long frame.
    /// </summary>
    [DefaultExecutionOrder(-1000)]
    public class FactoryWarmup : MonoBehaviour
    {
        [Tooltip("One view point per room; each is rendered in four directions.")]
        [SerializeField] private Vector3[] viewPoints;

        private void Start()
        {
            var go = new GameObject("__warmup") { hideFlags = HideFlags.HideAndDontSave };
            var cam = go.AddComponent<Camera>();
            var main = Camera.main;
            if (main != null) cam.CopyFrom(main);
            cam.enabled = false;
            cam.useOcclusionCulling = false;
            cam.fieldOfView = 100f;
            var target = RenderTexture.GetTemporary(256, 144, 24);
            cam.targetTexture = target;
            foreach (var p in viewPoints)
            {
                go.transform.position = p;
                for (int i = 0; i < 4; i++)
                {
                    go.transform.rotation = Quaternion.Euler(0f, i * 90f, 0f);
                    cam.Render();
                }
            }
            cam.targetTexture = null;
            RenderTexture.ReleaseTemporary(target);
            Destroy(go);
            Destroy(this);
        }
    }
}
