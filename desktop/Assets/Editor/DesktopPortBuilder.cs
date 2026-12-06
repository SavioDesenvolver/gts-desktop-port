// DesktopPortBuilder.cs - Unity 4.6.8f1 editor build script
//
// Drop this file into  <UnityProject>/Assets/Editor/  after reconstructing the
// project from the APK (see desktop/README.md).  It builds both native players
// and wires in the GtsDesktopBootstrap runtime component.
//
// Batch mode:
//   Unity.exe -batchmode -quit -projectPath <proj> -executeMethod DesktopPortBuilder.BuildWindows
//   Unity.exe -batchmode -quit -projectPath <proj> -executeMethod DesktopPortBuilder.BuildLinux
//
// Menu:
//   GTS Desktop / Build Windows x64
//   GTS Desktop / Build Linux x86_64

using System;
using System.IO;
using UnityEditor;
using UnityEngine;

public static class DesktopPortBuilder
{
    // Adjust if the reconstructed scenes live elsewhere.
    static readonly string[] DefaultScenes = new string[]
    {
        "Assets/Scenes/SplashScreen.unity",
        "Assets/Scenes/level1.unity",
        "Assets/Scenes/Menu.unity",
        "Assets/Scenes/Repair.unity",
    };

    const string Product = "Grand Truck Simulator";
    const string Company = "Pulsar";
    const string ExeName = "GrandTruckSimulator";

    static string ProjectRoot
    {
        get { return Directory.GetParent(Application.dataPath).FullName; }
    }

    [MenuItem("GTS Desktop/Build Windows x64")]
    public static void BuildWindows()
    {
        Prepare();
        string outDir = Path.Combine(Path.Combine(ProjectRoot, "build"), "win64");
        Directory.CreateDirectory(outDir);
        string exe = Path.Combine(outDir, ExeName + ".exe");
        Build(BuildTarget.StandaloneWindows64, exe);
        Debug.Log("[GTS] Windows build -> " + exe);
    }

    [MenuItem("GTS Desktop/Build Linux x86_64")]
    public static void BuildLinux()
    {
        Prepare();
        string outDir = Path.Combine(Path.Combine(ProjectRoot, "build"), "linux64");
        Directory.CreateDirectory(outDir);
        string exe = Path.Combine(outDir, ExeName + ".x86_64");
        Build(GetLinuxTarget(), exe);
        Debug.Log("[GTS] Linux build -> " + exe);
    }

    static BuildTarget GetLinuxTarget()
    {
        // StandaloneLinux64 does not exist in every 4.x build; fall back safely.
        try { return (BuildTarget)Enum.Parse(typeof(BuildTarget), "StandaloneLinux64"); }
        catch { return (BuildTarget)Enum.Parse(typeof(BuildTarget), "StandaloneLinux"); }
    }

    static string[] GetScenes()
    {
        if (EditorBuildSettings.scenes != null && EditorBuildSettings.scenes.Length > 0)
        {
            string[] paths = new string[EditorBuildSettings.scenes.Length];
            for (int i = 0; i < paths.Length; i++)
                paths[i] = EditorBuildSettings.scenes[i].path;
            return paths;
        }
        return DefaultScenes;
    }

    static void Prepare()
    {
        PlayerSettings.productName = Product;
        PlayerSettings.companyName = Company;
        PlayerSettings.bundleIdentifier = "com.Pulsar.GrandTruckSimulator";
        PlayerSettings.bundleVersion = "1.13";

        PlayerSettings.defaultScreenWidth = 1280;
        PlayerSettings.defaultScreenHeight = 720;
        PlayerSettings.defaultIsFullScreen = true;
        PlayerSettings.defaultIsNativeResolution = true;
        PlayerSettings.runInBackground = true;
        PlayerSettings.resizableWindow = true;
        PlayerSettings.usePlayerLog = true;
        PlayerSettings.displayResolutionDialog = ResolutionDialogSetting.Disabled;

        EditorUserBuildSettings.development = false;
        EditorUserBuildSettings.allowDebugging = false;

        EnsureBootstrap();
    }

    // Inject the runtime bootstrap into the first scene so it survives all
    // level loads (DontDestroyOnLoad) and can seed prefs / lift the FPS cap.
    static void EnsureBootstrap()
    {
        string scene = GetScenes()[0];
        if (!File.Exists(scene))
        {
            Debug.LogWarning("[GTS] first scene not found, skipping bootstrap injection: " + scene);
            return;
        }
        EditorApplication.OpenScene(scene);
        GameObject go = GameObject.Find("GtsDesktopBootstrap");
        if (go == null)
        {
            go = new GameObject("GtsDesktopBootstrap");
            go.AddComponent<GtsDesktopBootstrap>();
            EditorApplication.SaveScene(scene);
            Debug.Log("[GTS] injected GtsDesktopBootstrap into " + scene);
        }
    }

    static void Build(BuildTarget target, string outputPath)
    {
        string[] scenes = GetScenes();
        Debug.Log("[GTS] building " + target + " with " + scenes.Length + " scene(s)");
        object result = BuildPipeline.BuildPlayer(scenes, outputPath, target, BuildOptions.None);

        string err = result as string;
        if (!string.IsNullOrEmpty(err))
            throw new Exception("[GTS] build failed: " + err);
    }
}
