using System.IO;
using Kagemura.CameraRig;
using Kagemura.LevelTools;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Kagemura.DevTools
{
    /// <summary>
    /// Renders every level to a PNG without entering Play mode: once at the spawn point and once
    /// partway through, so you can check the art pass and that the backdrop covers the whole run.
    /// Output goes to LevelPreviews/ at the project root (ignored by git).
    ///
    /// Draws the two cameras one after the other into the same texture, backdrop first, rather
    /// than relying on the URP stack — the stack is what is being checked, so it should not also
    /// be what draws the check. The backdrop camera is moved the way BackgroundRig would move it.
    /// </summary>
    public static class LevelPreviewCapture
    {
        private const int Width = 1600, Height = 900;

        [MenuItem("Kagemura/Dev/Capture Level Previews")]
        public static void CaptureAll()
        {
            string outDir = Path.Combine(Directory.GetCurrentDirectory(), "LevelPreviews");
            Directory.CreateDirectory(outDir);

            foreach (string sceneName in LevelSceneSetup.LevelSceneNames)
            {
                string path = LevelSceneSetup.ScenePathFor(sceneName);
                if (!File.Exists(path)) continue;

                var scene = EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
                Capture(scene, Path.Combine(outDir, $"{sceneName} - start.png"), 0f);
                Capture(scene, Path.Combine(outDir, $"{sceneName} - later.png"), 0.6f);
            }

            Debug.Log($"[LevelPreviewCapture] Wrote previews to {outDir}");
        }

        private static void Capture(Scene scene, string file, float through)
        {
            Camera gameplay = null, backdrop = null;
            foreach (var root in scene.GetRootGameObjects())
            foreach (var cam in root.GetComponentsInChildren<Camera>(true))
            {
                if (cam.GetComponent<BackgroundRig>() != null) backdrop = cam;
                else if (cam.orthographic) gameplay = cam;
            }
            if (gameplay == null) return;

            var gameplayStart = gameplay.transform.position;
            var backdropStart = backdrop != null ? backdrop.transform.position : Vector3.zero;

            // "Partway through": slide toward the level exit, if there is one.
            var exit = GameObject.Find("Level Exit");
            float travel = exit != null ? (exit.transform.position.x - gameplayStart.x) * through : 0f;
            gameplay.transform.position = gameplayStart + Vector3.right * travel;
            if (backdrop != null) backdrop.transform.position = backdropStart + Vector3.right * travel * 0.85f;

            var rt = new RenderTexture(Width, Height, 24);
            var oldFlags = gameplay.clearFlags;

            if (backdrop != null)
            {
                backdrop.targetTexture = rt;
                backdrop.Render();
                backdrop.targetTexture = null;
                gameplay.clearFlags = CameraClearFlags.Depth;
            }

            var data = gameplay.GetComponent<UnityEngine.Rendering.Universal.UniversalAdditionalCameraData>();
            var oldType = data != null ? data.renderType : default;
            if (data != null) data.renderType = UnityEngine.Rendering.Universal.CameraRenderType.Base;
            var oldMask = gameplay.cullingMask;

            gameplay.targetTexture = rt;
            gameplay.Render();
            gameplay.targetTexture = null;

            gameplay.clearFlags = oldFlags;
            gameplay.cullingMask = oldMask;
            if (data != null) data.renderType = oldType;
            gameplay.transform.position = gameplayStart;
            if (backdrop != null) backdrop.transform.position = backdropStart;

            var prev = RenderTexture.active;
            RenderTexture.active = rt;
            var tex = new Texture2D(Width, Height, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
            tex.Apply();
            RenderTexture.active = prev;

            File.WriteAllBytes(file, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
            rt.Release();
            Object.DestroyImmediate(rt);
        }
    }
}
