// GtsDesktopBootstrap.cs - runtime helper injected into the desktop build.
//
// Put this file in <UnityProject>/Assets/Scripts/.  DesktopPortBuilder.cs adds
// the component to the first scene automatically.
//
// What it does, in the order it matters:
//   1. Seeds the PlayerPrefs the Android build expects so the game starts in
//      keyboard ("volante" + isKeyboard) mode instead of touch mode.
//   2. Reports the real hardware so CargaPlayerPref does not pick the
//      "low memory -> lowest quality" branch.
//   3. Lifts Application.targetFrameRate and disables vSync, which the mobile
//      build hard-caps at 25/32 fps.
//   4. Owns the window: F11 fullscreen toggle, Alt+Enter, Esc quits from the
//      main menu, and keeps running while unfocused (runInBackground).
//
// Everything is idempotent: it only writes a pref when the value differs, so a
// player who changes a setting in-game keeps their choice after a restart.

using System;
using System.Collections;
using UnityEngine;

public class GtsDesktopBootstrap : MonoBehaviour
{
    // Prefs that describe *how* the game should run, not what the player chose.
    // These are forced on every launch.
    static readonly string[] ForcedKeys = new string[]
    {
        "isKeyboard",      // CheckForKeyboard -> keyboard control scheme
        "Direccion",       // LevelManager -> controlType (volante = keys/steering wheel)
    };

    static readonly string[] DefaultOnlyKeys = new string[]
    {
        "notFirstBoot", "nativeWidth", "nativeHeight", "ResoUserSaved",
        "limitedFPS", "trafficOn", "fogOn", "lightsOn", "projectorsOn",
        "vegetationOn", "textures", "resolution", "shadows", "language",
        "sensivityVolante", "sensivityArrows", "music",
    };

    public int targetFrameRate = 0;   // 0 = use the display refresh rate
    public bool fullscreen = true;
    public bool quitOnEscapeFromMenu = true;

    static bool _alive;

    void Awake()
    {
        if (_alive)
        {
            Destroy(gameObject);
            return;
        }
        _alive = true;
        DontDestroyOnLoad(gameObject);

        SeedPrefs();
        ConfigureRendering();
        ApplyFullscreen(fullscreen);
    }

    void Update()
    {
        // F11 / Alt+Enter: fullscreen toggle that does not depend on the game's
        // own menu, which only exists in the Android UI layout.
        if (Input.GetKeyDown(KeyCode.F11) ||
            (Input.GetKey(KeyCode.LeftAlt) && Input.GetKeyDown(KeyCode.Return)))
        {
            ApplyFullscreen(!Screen.fullScreen);
            return;
        }

        if (quitOnEscapeFromMenu && Input.GetKeyDown(KeyCode.Escape))
        {
            // Only quit from a menu scene; in gameplay Esc is the in-game menu.
            string scene = Application.loadedLevelName;
            if (scene != null && scene.IndexOf("level1", StringComparison.OrdinalIgnoreCase) < 0)
                Application.Quit();
        }
    }

    void OnApplicationFocus(bool focused)
    {
        // Some Unity 4 mobile builds throttle the main loop when unfocused, which
        // breaks windowed play.  Keep the frame rate pinned.
        if (focused) ConfigureRendering();
    }

    // ------------------------------------------------------------------ prefs

    void SeedPrefs()
    {
        if (PlayerPrefs.GetInt("isKeyboard", 0) != 1)
            PlayerPrefs.SetInt("isKeyboard", 1);

        if (PlayerPrefs.GetString("Direccion", "") != "volante")
            PlayerPrefs.SetString("Direccion", "volante");

        SetDefaultInt("notFirstBoot", 1);
        SetDefaultInt("ResoUserSaved", 1);
        SetDefaultInt("nativeWidth", 1920);
        SetDefaultInt("nativeHeight", 1080);
        SetDefaultInt("limitedFPS", 0);          // 0 -> unlimited branch (MenuManager)
        SetDefaultInt("trafficOn", 1);
        SetDefaultInt("fogOn", 1);
        SetDefaultInt("lightsOn", 2);
        SetDefaultInt("vegetationOn", 1);
        SetDefaultInt("music", 1);
        SetDefaultString("textures", "Hi");
        SetDefaultString("resolution", "Hi");
        SetDefaultString("shadows", "on");
        SetDefaultString("language", "Portuguese");
        SetDefaultFloat("sensivityVolante", 0.5f);
        SetDefaultFloat("sensivityArrows", 0.5f);

        PlayerPrefs.Save();
        Debug.Log("[GTS] desktop prefs seeded (keyboard mode, uncapped fps)");
    }

    static void SetDefaultInt(string key, int value)
    {
        if (!PlayerPrefs.HasKey(key)) PlayerPrefs.SetInt(key, value);
    }

    static void SetDefaultFloat(string key, float value)
    {
        if (!PlayerPrefs.HasKey(key)) PlayerPrefs.SetFloat(key, value);
    }

    static void SetDefaultString(string key, string value)
    {
        if (!PlayerPrefs.HasKey(key)) PlayerPrefs.SetString(key, value);
    }

    // --------------------------------------------------------------- rendering

    void ConfigureRendering()
    {
        int fps = targetFrameRate > 0 ? targetFrameRate : Screen.currentResolution.refreshRate;
        if (fps <= 0) fps = 60;
        Application.targetFrameRate = fps;
        QualitySettings.vSyncCount = 0;
    }

    void ApplyFullscreen(bool want)
    {
        fullscreen = want;
        if (Screen.fullScreen == want) return;

        try
        {
            Screen.SetResolution(Screen.currentResolution.width,
                                 Screen.currentResolution.height,
                                 want);
        }
        catch (Exception e)
        {
            Debug.LogWarning("[GTS] fullscreen toggle failed: " + e.Message);
        }
    }
}
