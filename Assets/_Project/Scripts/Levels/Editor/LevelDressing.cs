using System.Collections.Generic;
using System.IO;
using Kagemura.Art;
using Kagemura.CameraRig;
using Kagemura.Enemies;
using Kagemura.Levels;
using Kagemura.Narrative;
using Kagemura.Player;
using Kagemura.UI;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

namespace Kagemura.LevelTools
{
    /// <summary>
    /// Step 7: dress the greybox levels. Pixel-art characters, tiled terrain, a torii for the
    /// exit, the seasonal backdrop on the step-10 background camera, and the story beats (§3.2).
    ///
    /// Like step 6 this fits into the scenes that already exist rather than rebuilding them, and
    /// every change is "find by name, else create", so it is safe to run as often as you like —
    /// after regenerating the art, after step 5 has rebuilt a level, or after tuning a LevelData.
    ///
    /// The backdrop is 2D art on the 3D rig (decided 2026-12-01): flat pixel-art cards at real
    /// depths in front of BackgroundRig's perspective camera. Parallax comes from the depth for
    /// free, and gameplay never sees the cards because they sit on their own layer.
    /// </summary>
    public static class LevelDressing
    {
        private const string ArtFolder = "Assets/_Project/Art";
        private const string CharacterArtFolder = "Assets/_Project/Scripts/CharacterArt";
        private const string DialogueFolder = "Assets/_Project/Scripts/DialogueData";
        public const string BackgroundLayerName = "Background";

        private const float PixelsPerUnit = Kagemura.Art.EditorTools.PixelArtImporter.PixelsPerUnit;

        // ------------------------------------------------------------------ backdrop layout

        private const float BackdropFov = 40f;
        private const float BackdropFollow = 0.85f;
        private static readonly Vector3 BackdropOffset = new Vector3(0f, 0f, -40f);

        /// <summary>
        /// Each card: how far in front of the background camera it sits, how tall it is in view
        /// heights at that distance, and how far its centre is lifted above the view centre (also
        /// in view heights). Further cards drift less as the camera travels — that is the parallax.
        ///
        /// Solved so each layer's skyline lands at a set height on screen — the far peak at ~78%,
        /// the mid hills at ~45%, the near ridge at ~28% — and the mid and near cards still reach
        /// below the bottom edge, so a pit never shows a seam. Change the art's skyline rows in
        /// generate.py and these need solving again: screen = 0.5 + lift + height * (0.5 - row).
        /// </summary>
        private static readonly (string file, float depth, float heightScale, float lift, int order)[] Cards =
        {
            ("sky",  220f, 1.30f,  0.000f, -400),
            ("far",  150f, 1.15f,  0.000f, -300),
            ("mid",   95f, 1.60f,  0.254f, -200),
            ("near",  55f, 2.20f,  0.594f, -100),
        };

        // ------------------------------------------------------------------ story placement

        /// <summary>Which beat opens which level (§3.2: one per season transition).</summary>
        private static readonly Dictionary<string, string> OpeningBeat = new Dictionary<string, string>
        {
            { "Level 01 Spring", "01 Spring - The Burned Teahouse" },
            { "Level 02 Summer", "02 Summer - The Storm Road" },
            { "Level 03 Autumn", "03 Autumn - The Old Village Road" },
            { "Level 04 Winter", "04 Winter - Above the Snowline" },
            { "Boss Arena",      "05 Arena - The Red Feather" },
        };

        private const string PhaseTwoBeat = "06 Boss Phase 2 - The Mask Breaks";
        private const string EndingBeat = "07 Ending - Part One";
        private const string VictoryTitle = "END OF PART ONE";

        // ------------------------------------------------------------------ entry point

        [MenuItem("Kagemura/Setup/7. Dress the Levels (pixel art, backdrop, story beats)")]
        public static void DressLevels()
        {
            AssetDatabase.Refresh();

            int backgroundLayer = EnsureLayer(BackgroundLayerName);
            if (backgroundLayer < 0) return;

            var art = BuildCharacterArt();
            int dressed = 0;

            foreach (string sceneName in LevelSceneSetup.LevelSceneNames)
            {
                var data = AssetDatabase.LoadAssetAtPath<LevelData>(LevelSceneSetup.DataPathFor(sceneName));
                string path = LevelSceneSetup.ScenePathFor(sceneName);

                if (data == null || !File.Exists(path))
                {
                    Debug.LogWarning($"[LevelDressing] '{sceneName}' has no level asset or no scene. " +
                                     "Run steps 4 and 5 first.");
                    continue;
                }

                var scene = EditorSceneManager.OpenScene(path, OpenSceneMode.Additive);

                DressPlayer(scene, art);
                DressEnemies(scene, art);
                DressTerrain(scene, data);
                DressExit(scene);
                DressBackdrop(scene, data, backgroundLayer);
                PlaceStory(scene, sceneName, data);

                EditorSceneManager.MarkSceneDirty(scene);
                EditorSceneManager.SaveScene(scene);
                EditorSceneManager.CloseScene(scene, removeScene: true);
                dressed++;
            }

            AssetDatabase.SaveAssets();
            Debug.Log($"[LevelDressing] Dressed {dressed} level scene(s).");
        }

        // ------------------------------------------------------------------ character art

        private static Dictionary<string, CharacterArt> BuildCharacterArt()
        {
            if (!AssetDatabase.IsValidFolder(CharacterArtFolder))
                AssetDatabase.CreateFolder("Assets/_Project/Scripts", "CharacterArt");

            var result = new Dictionary<string, CharacterArt>();

            result["Ren"] = Fill("Ren", a =>
            {
                a.idle = Frames("Ren/ren_idle");
                a.move = Frames("Ren/ren_run");
                a.jump = Frames("Ren/ren_jump");
                a.fall = Frames("Ren/ren_fall");
                a.dodge = Frames("Ren/ren_dodge");
                a.swordAttack = Frames("Ren/ren_sword");
                a.sickleAttack = Frames("Ren/ren_sickle");
                a.bowDraw = Frames("Ren/ren_bow");
                a.idleFps = 4f;
                a.moveFps = 16f;
                a.airFps = 5f;
                a.dodgeFps = 16f;
            });
            result["Rusher"] = Fill("Rusher", a => Yokai(a, "Rusher/rusher", 5f, 10f));
            result["Lantern"] = Fill("Lantern", a => Yokai(a, "Lantern/lantern", 5f, 10f));
            result["Guardian"] = Fill("Guardian", a => Yokai(a, "Guardian/guardian", 3f, 7f));
            result["Akabane"] = Fill("Akabane", a =>
            {
                Yokai(a, "Akabane/akabane", 4f, 9f);
                a.phase2Idle = Frames("Akabane/akabane_p2_idle");
                a.phase2Move = Frames("Akabane/akabane_p2_move");
            });

            return result;
        }

        private static void Yokai(CharacterArt a, string stem, float idleFps, float moveFps)
        {
            a.idle = Frames(stem + "_idle");
            a.move = Frames(stem + "_move");
            a.idleFps = idleFps;
            a.moveFps = moveFps;
        }

        private static CharacterArt Fill(string name, System.Action<CharacterArt> fill)
        {
            string path = $"{CharacterArtFolder}/{name}.asset";
            var asset = AssetDatabase.LoadAssetAtPath<CharacterArt>(path);
            if (asset == null)
            {
                asset = ScriptableObject.CreateInstance<CharacterArt>();
                AssetDatabase.CreateAsset(asset, path);
            }

            fill(asset);
            EditorUtility.SetDirty(asset);
            return asset;
        }


        /// <summary>stem_0, stem_1, ... for as many as generate.py drew.</summary>
        private static Sprite[] Frames(string stem)
        {
            var frames = new List<Sprite>();
            for (int i = 0; ; i++)
            {
                var sprite = AssetDatabase.LoadAssetAtPath<Sprite>($"{ArtFolder}/Sprites/Characters/{stem}_{i}.png");
                if (sprite == null) break;
                frames.Add(sprite);
            }
            if (frames.Count == 0)
                Debug.LogWarning($"[LevelDressing] No frames for {stem}. Run Tools/pixelart/generate.py.");
            return frames.ToArray();
        }

        private static Sprite Sprite(string relative)
        {
            string path = $"{ArtFolder}/{relative}";
            var sprite = AssetDatabase.LoadAssetAtPath<Sprite>(path);
            if (sprite == null)
                Debug.LogWarning($"[LevelDressing] No sprite at {path}. Run Tools/pixelart/generate.py.");
            return sprite;
        }

        private static void DressPlayer(Scene scene, Dictionary<string, CharacterArt> art)
        {
            var player = FindInScene<PlayerController>(scene);
            if (player == null) return;

            var renderer = player.GetComponent<SpriteRenderer>();
            if (renderer == null) return;

            var ren = art["Ren"];
            renderer.sprite = ren.idle != null && ren.idle.Length > 0 ? ren.idle[0] : renderer.sprite;
            renderer.drawMode = SpriteDrawMode.Simple;
            renderer.sortingOrder = 10;

            var animator = GetOrAdd<PlayerAnimator>(player.gameObject);
            animator.SetArt(ren);
            EditorUtility.SetDirty(animator);
            EditorUtility.SetDirty(renderer);
        }

        private static void DressEnemies(Scene scene, Dictionary<string, CharacterArt> art)
        {
            foreach (var enemy in FindAllInScene<EnemyBase>(scene))
            {
                string key = enemy switch
                {
                    BossController _ => "Akabane",
                    EnemyRanged _ => "Lantern",
                    EnemyShielded _ => "Guardian",
                    _ => "Rusher"
                };
                var set = art[key];

                var renderer = enemy.GetComponentInChildren<SpriteRenderer>();
                if (renderer == null) continue;

                // The greybox body was a unit square stretched to the collider; the art is drawn
                // at its own size, with its feet on the collider's bottom edge.
                renderer.transform.localScale = Vector3.one;
                renderer.transform.localPosition = Vector3.zero;
                if (set.idle != null && set.idle.Length > 0) renderer.sprite = set.idle[0];
                renderer.drawMode = SpriteDrawMode.Simple;

                // White, so the art shows its own colours and the tints multiply over it. The
                // boss used to be red here because red was all its greybox could say.
                renderer.color = Color.white;
                renderer.sortingOrder = 5;

                var animator = GetOrAdd<EnemyAnimator>(enemy.gameObject);
                animator.SetArt(set);
                EditorUtility.SetDirty(animator);
                EditorUtility.SetDirty(renderer);
            }
        }

        // ------------------------------------------------------------------ terrain and exit

        private static string SeasonKey(Season season) => season switch
        {
            Season.Spring => "spring",
            Season.Summer => "summer",
            Season.Autumn => "autumn",
            Season.Winter => "winter",
            _ => "arena"
        };

        /// <summary>
        /// Slabs keep their colliders and positions; only how they are drawn changes. Sizes come
        /// from the LevelData rather than the transform, because after the first dressing the
        /// transform is unit scale and no longer says how big the slab is.
        /// </summary>
        private static void DressTerrain(Scene scene, LevelData data)
        {
            var ground = FindRoot(scene, "Ground");
            if (ground == null || data.slabs == null) return;

            string key = SeasonKey(data.season);
            var fill = Sprite($"Sprites/Terrain/{key}_fill.png");
            var top = Sprite($"Sprites/Terrain/{key}_top.png");

            for (int i = 0; i < data.slabs.Length; i++)
            {
                var slabTransform = ground.transform.Find($"Slab {i + 1:00}");
                if (slabTransform == null) continue;

                var slab = data.slabs[i];
                var go = slabTransform.gameObject;
                go.transform.position = slab.Center;
                go.transform.localScale = Vector3.one;

                if (go.TryGetComponent<BoxCollider2D>(out var box))
                {
                    box.size = slab.Size;
                    box.offset = Vector2.zero;
                    EditorUtility.SetDirty(box);
                }

                if (go.TryGetComponent<SpriteRenderer>(out var renderer))
                {
                    renderer.sprite = fill;
                    renderer.drawMode = SpriteDrawMode.Tiled;
                    renderer.tileMode = SpriteTileMode.Continuous;
                    renderer.size = slab.Size;
                    renderer.color = Color.white;
                    renderer.sortingOrder = 0;
                    EditorUtility.SetDirty(renderer);
                }

                // The top edge: half a unit tall, its lower half over the slab and its upper half
                // (grass, snow, blossom) standing on the walkable surface.
                var edge = go.transform.Find("Top");
                if (edge == null)
                {
                    edge = new GameObject("Top", typeof(SpriteRenderer)).transform;
                    edge.SetParent(go.transform, false);
                }
                edge.gameObject.layer = go.layer;
                edge.localPosition = new Vector3(0f, slab.Size.y * 0.5f, 0f);
                edge.localScale = Vector3.one;

                var edgeRenderer = edge.GetComponent<SpriteRenderer>();
                edgeRenderer.sprite = top;
                edgeRenderer.drawMode = SpriteDrawMode.Tiled;
                edgeRenderer.tileMode = SpriteTileMode.Continuous;
                edgeRenderer.size = new Vector2(slab.Size.x, top != null ? top.rect.height / PixelsPerUnit : 0.5f);
                edgeRenderer.sortingOrder = 1;
                EditorUtility.SetDirty(edgeRenderer);
            }
        }

        private static void DressExit(Scene scene)
        {
            var exit = FindRoot(scene, "Level Exit");
            if (exit == null) return;

            var marker = exit.transform.Find("Marker");
            if (marker == null || !marker.TryGetComponent<SpriteRenderer>(out var renderer)) return;

            marker.localScale = Vector3.one;
            marker.localPosition = Vector3.zero;
            renderer.sprite = Sprite("Sprites/Props/torii.png");
            renderer.color = Color.white;
            renderer.sortingOrder = -1;
            EditorUtility.SetDirty(renderer);
        }

        // ------------------------------------------------------------------ backdrop

        private static void DressBackdrop(Scene scene, LevelData data, int backgroundLayer)
        {
            var gameplay = FindGameplayCamera(scene);
            if (gameplay == null)
            {
                Debug.LogWarning($"[LevelDressing] '{scene.name}' has no gameplay camera; backdrop skipped.");
                return;
            }

            // --- the camera ---
            var camRoot = FindRoot(scene, "Background Camera") ?? NewRoot("Background Camera", scene);
            var cam = GetOrAdd<Camera>(camRoot.gameObject);
            cam.orthographic = false;
            cam.fieldOfView = BackdropFov;
            cam.nearClipPlane = 1f;
            cam.farClipPlane = 600f;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = data.skyColor;
            cam.cullingMask = 1 << backgroundLayer;
            cam.depth = gameplay.depth - 1;
            camRoot.transform.position = gameplay.transform.position + BackdropOffset;
            camRoot.transform.rotation = Quaternion.identity;

            // The URP stack is wired here as well as at runtime by BackgroundRig, so the Game view
            // shows the finished picture in edit mode too, not only once Play is pressed.
            var backdropData = cam.GetUniversalAdditionalCameraData();
            var gameplayData = gameplay.GetUniversalAdditionalCameraData();
            backdropData.renderType = CameraRenderType.Base;
            gameplayData.renderType = CameraRenderType.Overlay;
            backdropData.cameraStack.RemoveAll(c => c == null);
            if (!backdropData.cameraStack.Contains(gameplay)) backdropData.cameraStack.Add(gameplay);
            gameplay.cullingMask &= ~(1 << backgroundLayer);

            var rig = GetOrAdd<BackgroundRig>(camRoot.gameObject);
            var so = new SerializedObject(rig);
            so.FindProperty("gameplayCamera").objectReferenceValue = gameplay;
            so.FindProperty("backgroundLayers").intValue = 1 << backgroundLayer;
            so.FindProperty("followFactor").floatValue = BackdropFollow;
            so.FindProperty("offset").vector3Value = BackdropOffset;
            so.FindProperty("skyColor").colorValue = data.skyColor;
            so.ApplyModifiedPropertiesWithoutUndo();

            EditorUtility.SetDirty(cam);
            EditorUtility.SetDirty(backdropData);
            EditorUtility.SetDirty(gameplayData);
            EditorUtility.SetDirty(gameplay);

            // --- the cards ---
            var root = FindRoot(scene, "Backdrop") ?? NewRoot("Backdrop", scene);
            root.layer = backgroundLayer;
            root.transform.position = Vector3.zero;

            data.GetHorizontalBounds(out float minX, out float maxX);
            Vector3 camStart = camRoot.transform.position;
            float span = maxX - minX;
            float halfTan = Mathf.Tan(BackdropFov * 0.5f * Mathf.Deg2Rad);
            string key = SeasonKey(data.season);

            foreach (var card in Cards)
            {
                var sprite = Sprite($"Backgrounds/{key}/{card.file}.png");
                if (sprite == null) continue;

                var t = root.transform.Find(card.file);
                if (t == null)
                {
                    t = new GameObject(card.file, typeof(SpriteRenderer)).transform;
                    t.SetParent(root.transform, false);
                }
                t.gameObject.layer = backgroundLayer;

                float viewHeight = 2f * card.depth * halfTan;
                float height = viewHeight * card.heightScale;
                float nativeHeight = sprite.rect.height / PixelsPerUnit;
                float scale = height / nativeHeight;

                // Wide enough to cover everywhere the background camera travels, plus a screen
                // either side.
                float viewWidth = viewHeight * 16f / 9f;
                float width = span * BackdropFollow + viewWidth * 2.5f;
                float centreX = camStart.x + BackdropFollow * ((minX + maxX) * 0.5f - gameplay.transform.position.x);

                t.position = new Vector3(centreX, camStart.y + card.lift * viewHeight, camStart.z + card.depth);
                t.localScale = new Vector3(scale, scale, 1f);

                var r = t.GetComponent<SpriteRenderer>();
                r.sprite = sprite;
                r.drawMode = SpriteDrawMode.Tiled;
                r.tileMode = SpriteTileMode.Continuous;
                r.size = new Vector2(width / scale, nativeHeight);
                r.sortingOrder = card.order;
                r.color = Color.white;
                EditorUtility.SetDirty(r);
            }
        }

        private static Camera FindGameplayCamera(Scene scene)
        {
            foreach (var cam in FindAllInScene<Camera>(scene))
                if (cam.GetComponent<BackgroundRig>() == null && cam.orthographic) return cam;
            return null;
        }

        // ------------------------------------------------------------------ story

        private static void PlaceStory(Scene scene, string sceneName, LevelData data)
        {
            if (FindInScene<DialogueUI>(scene) == null)
                NewRoot("Dialogue UI", scene).AddComponent<DialogueUI>();

            int playerLayer = LayerMask.NameToLayer("Player");

            if (OpeningBeat.TryGetValue(sceneName, out string beatName))
            {
                var beat = LoadBeat(beatName);
                var trigger = FindRoot(scene, "Story Beat") ?? NewRoot("Story Beat", scene);
                // A few steps in rather than on the spawn point, so the level is on screen and
                // the player has moved before the box opens.
                trigger.transform.position = new Vector3(data.playerStart.x + 3f, data.playerStart.y + 2f, 0f);

                var box = GetOrAdd<BoxCollider2D>(trigger.gameObject);
                box.isTrigger = true;
                box.size = new Vector2(1.5f, 14f);

                var dt = GetOrAdd<DialogueTrigger>(trigger.gameObject);
                var so = new SerializedObject(dt);
                so.FindProperty("dialogue").objectReferenceValue = beat;
                so.FindProperty("triggerLayers").intValue = playerLayer >= 0 ? 1 << playerLayer : 0;
                so.ApplyModifiedPropertiesWithoutUndo();
            }

            var boss = FindInScene<BossController>(scene);
            if (boss == null) return;

            var beats = FindInScene<BossStoryBeats>(scene);
            if (beats == null) beats = NewRoot("Boss Story Beats", scene).AddComponent<BossStoryBeats>();
            beats.Configure(boss, LoadBeat(PhaseTwoBeat));
            EditorUtility.SetDirty(beats);

            var end = FindInScene<EndScreen>(scene);
            if (end != null)
            {
                var so = new SerializedObject(end);
                so.FindProperty("victoryBeat").objectReferenceValue = LoadBeat(EndingBeat);
                so.FindProperty("victoryTitle").stringValue = VictoryTitle;
                so.ApplyModifiedPropertiesWithoutUndo();
            }
        }

        private static DialogueData LoadBeat(string name)
        {
            var beat = AssetDatabase.LoadAssetAtPath<DialogueData>($"{DialogueFolder}/{name}.asset");
            if (beat == null) Debug.LogWarning($"[LevelDressing] No story beat '{name}' in {DialogueFolder}.");
            return beat;
        }

        // ------------------------------------------------------------------ helpers

        /// <summary>Find or claim a user layer. Returns its index, or -1 with an error.</summary>
        public static int EnsureLayer(string name)
        {
            int existing = LayerMask.NameToLayer(name);
            if (existing >= 0) return existing;

            var tagManager = new SerializedObject(
                AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/TagManager.asset")[0]);
            var layers = tagManager.FindProperty("layers");

            for (int i = 8; i < layers.arraySize; i++)
            {
                var slot = layers.GetArrayElementAtIndex(i);
                if (!string.IsNullOrEmpty(slot.stringValue)) continue;

                slot.stringValue = name;
                tagManager.ApplyModifiedPropertiesWithoutUndo();
                return i;
            }

            Debug.LogError($"[LevelDressing] No free layer for '{name}'.");
            return -1;
        }

        /// <summary>
        /// Not <c>GetComponent() ?? AddComponent()</c>: in the editor a missing component comes
        /// back as Unity's fake null, which <c>??</c> treats as a real object.
        /// </summary>
        private static T GetOrAdd<T>(GameObject go) where T : Component
        {
            var existing = go.GetComponent<T>();
            return existing != null ? existing : go.AddComponent<T>();
        }

        private static GameObject NewRoot(string name, Scene scene)
        {
            var go = new GameObject(name);
            SceneManager.MoveGameObjectToScene(go, scene);
            return go;
        }

        private static GameObject FindRoot(Scene scene, string name)
        {
            foreach (var root in scene.GetRootGameObjects())
                if (root.name == name) return root;
            return null;
        }

        private static T FindInScene<T>(Scene scene) where T : Component
        {
            foreach (var root in scene.GetRootGameObjects())
            {
                var found = root.GetComponentInChildren<T>(true);
                if (found != null) return found;
            }
            return null;
        }

        private static List<T> FindAllInScene<T>(Scene scene) where T : Component
        {
            var all = new List<T>();
            foreach (var root in scene.GetRootGameObjects())
                all.AddRange(root.GetComponentsInChildren<T>(true));
            return all;
        }
    }
}
