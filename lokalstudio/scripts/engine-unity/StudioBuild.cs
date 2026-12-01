using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class StudioBuild {
    public static void Run() {
        var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        var surface=new Material(Shader.Find("Standard"));
        AssetDatabase.CreateAsset(surface,"Assets/StudioSurface.mat");
        new GameObject("Studio").AddComponent<StudioEncounter>().surface=surface;
        const string scenePath="Assets/Encounter.unity";
        if (!EditorSceneManager.SaveScene(scene,scenePath)) throw new IOException(scenePath);
        var target=Path.GetFullPath(Path.Combine(Application.dataPath,"../Player/Encounter.exe"));
        var report=BuildPipeline.BuildPlayer(new[]{scenePath},target,BuildTarget.StandaloneWindows64,BuildOptions.None);
        if (report.summary.result!=BuildResult.Succeeded) throw new IOException("Unity build: "+report.summary.result);
    }
}
