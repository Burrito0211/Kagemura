using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace Kagemura.DevTools.EditorTools
{
    /// <summary>
    /// Lets a tool outside Unity (a script, or Claude Code) run one of the project's own
    /// Kagemura/... menu items in an editor that is already open, by dropping a file:
    ///
    ///     Temp/editor-command.txt          one line: the menu path, e.g. "Kagemura/Setup/7. Dress the Levels (pixel art, backdrop, story beats)"
    ///     Temp/editor-command-result.txt   written back: OK or FAILED, then everything logged while it ran
    ///
    /// Why: Unity can't be launched from the command line on this machine (no headless licence),
    /// and a second editor can't open a project that is already open, so the open editor has to
    /// run the step itself.
    ///
    /// Only menu items under "Kagemura/" are accepted, so the file can't drive arbitrary editor
    /// commands. Temp/ is git-ignored and local to this machine.
    /// </summary>
    [InitializeOnLoad]
    public static class EditorCommandBridge
    {
        private const string CommandFile = "Temp/editor-command.txt";
        private const string ResultFile = "Temp/editor-command-result.txt";
        private const string AllowedPrefix = "Kagemura/";
        private const double PollSeconds = 1.0;

        private static double _nextPoll;

        static EditorCommandBridge()
        {
            EditorApplication.update += Poll;
        }

        private static void Poll()
        {
            if (EditorApplication.timeSinceStartup < _nextPoll) return;
            _nextPoll = EditorApplication.timeSinceStartup + PollSeconds;

            if (!File.Exists(CommandFile)) return;
            // Wait out compiles and play mode: a menu step run mid-reload would see half the code.
            if (EditorApplication.isCompiling || EditorApplication.isUpdating ||
                EditorApplication.isPlayingOrWillChangePlaymode) return;

            string menuPath;
            try
            {
                menuPath = File.ReadAllText(CommandFile).Trim();
                File.Delete(CommandFile);
            }
            catch (IOException)
            {
                return; // still being written; try again next poll
            }

            Run(menuPath);
        }

        private static void Run(string menuPath)
        {
            var log = new StringBuilder();
            bool failed = false;

            void Capture(string message, string stack, LogType type)
            {
                log.Append('[').Append(type).Append("] ").AppendLine(message);
                if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert)
                {
                    failed = true;
                    if (!string.IsNullOrEmpty(stack)) log.AppendLine(stack);
                }
            }

            if (!menuPath.StartsWith(AllowedPrefix))
            {
                log.AppendLine($"Refused: only {AllowedPrefix}... menu items can be run this way. Got \"{menuPath}\".");
                failed = true;
            }
            else
            {
                Application.logMessageReceived += Capture;
                try
                {
                    if (!EditorApplication.ExecuteMenuItem(menuPath))
                    {
                        log.AppendLine($"No menu item at \"{menuPath}\".");
                        failed = true;
                    }
                }
                catch (System.Exception e)
                {
                    log.AppendLine(e.ToString());
                    failed = true;
                }
                finally
                {
                    Application.logMessageReceived -= Capture;
                }
            }

            File.WriteAllText(ResultFile, (failed ? "FAILED" : "OK") + "\n" + menuPath + "\n" + log);
            Debug.Log($"[EditorCommandBridge] {(failed ? "FAILED" : "OK")}: {menuPath}");
        }
    }
}
