using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Kagemura.DevTools
{
    /// <summary>
    /// Build Order step 14: one command that produces the build playtesters get.
    ///
    /// A release build on purpose, not a development one. The dev spawn menu only answers in
    /// debug builds, so a tester cannot drop enemies into a level and turn its playtest row into
    /// noise; and there is no development console in the corner to read as part of the game.
    ///
    /// Uses the scene list in Build Settings as it stands ('Kagemura/Setup/3' writes it), so the
    /// build cannot disagree with what Play mode loads.
    ///
    /// Also callable from the command line:
    ///   Unity.exe -batchmode -quit -projectPath . -executeMethod
    ///     Kagemura.DevTools.PlaytestBuild.BuildWindows
    /// </summary>
    public static class PlaytestBuild
    {
        // Under Builds/, which .gitignore already excludes.
        private const string OutputFolder = "Builds/Playtest";
        private const string ExeName = "Kagemura-Playtest.exe";

        [MenuItem("Kagemura/Build/Playtest Build (Windows)")]
        public static void BuildWindows()
        {
            string[] scenes = EditorBuildSettings.scenes
                .Where(s => s.enabled)
                .Select(s => s.path)
                .ToArray();

            if (scenes.Length == 0)
            {
                Debug.LogError("[PlaytestBuild] No scenes in Build Settings. Run 'Kagemura/Setup/3' " +
                               "first.");
                if (Application.isBatchMode) EditorApplication.Exit(1);
                return;
            }

            // Wiped first, so a session log from an earlier test run on this machine is never
            // zipped up and handed to the next tester as though it were part of the build.
            if (Directory.Exists(OutputFolder)) Directory.Delete(OutputFolder, true);

            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = Path.Combine(OutputFolder, ExeName),
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None
            });

            var summary = report.summary;
            if (summary.result == BuildResult.Succeeded)
            {
                // Burst drops its debug symbols beside the exe, named so you know not to ship
                // them. Removed here so the folder can be zipped as-is.
                foreach (string dir in Directory.GetDirectories(OutputFolder,
                             "*_BurstDebugInformation_DoNotShip"))
                    Directory.Delete(dir, true);

                Debug.Log($"[PlaytestBuild] Built {scenes.Length} scenes to " +
                          $"{Path.GetFullPath(OutputFolder)} ({summary.totalSize / (1024 * 1024)} MB). " +
                          "Zip that folder and send it. Logs appear in PlaytestLogs beside the exe.");
                if (!Application.isBatchMode) EditorUtility.RevealInFinder(OutputFolder);
            }
            else
            {
                Debug.LogError($"[PlaytestBuild] Build {summary.result} with {summary.totalErrors} " +
                               "error(s). See the console above.");
                if (Application.isBatchMode) EditorApplication.Exit(1);
            }
        }
    }
}
