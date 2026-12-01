using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class StudioImport
{
    [Serializable]
    private class Result
    {
        public string version;
        public int renderers;
        public int triangles;
        public Vector3 bounds;
    }

    public static void Run()
    {
        const string asset = "Assets/StudioModel.fbx";
        AssetDatabase.ImportAsset(asset, ImportAssetOptions.ForceSynchronousImport);
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(asset);
        if (prefab == null) throw new InvalidDataException("FBX scene failed to import");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var model = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var renderers = model.GetComponentsInChildren<Renderer>(true);
        if (renderers.Length == 0) throw new InvalidDataException("FBX contains no renderers");
        var bounds = renderers[0].bounds;
        foreach (var r in renderers) bounds.Encapsulate(r.bounds);
        int triangles = 0;
        foreach (var r in renderers)
        {
            var mesh = r is SkinnedMeshRenderer skinned ? skinned.sharedMesh : r.GetComponent<MeshFilter>()?.sharedMesh;
            if (mesh == null) continue;
            for (int n = 0; n < mesh.subMeshCount; n++)
                if (mesh.GetTopology(n) == MeshTopology.Triangles) triangles += (int)mesh.GetIndexCount(n) / 3;
        }
        if (triangles == 0) throw new InvalidDataException("No renderable triangles");
        var camera = new GameObject("Vorschaukamera").AddComponent<Camera>();
        camera.tag = "MainCamera";
        camera.transform.position = bounds.center + new Vector3(1, 0.75f, -1.6f).normalized * Mathf.Max(1f, bounds.extents.magnitude * 3);
        camera.transform.LookAt(bounds.center);
        var light = new GameObject("Hauptlicht").AddComponent<Light>();
        light.type = LightType.Directional;
        light.transform.rotation = Quaternion.Euler(45, -30, 0);
        const string target = "Assets/StudioScene.unity";
        if (!EditorSceneManager.SaveScene(scene, target)) throw new IOException("Could not save scene");
        var loaded = EditorSceneManager.OpenScene(target, OpenSceneMode.Single);
        if (!loaded.IsValid() || loaded.rootCount != 3) throw new InvalidDataException("Saved scene failed to load");
        string report = Path.Combine(Path.GetDirectoryName(Application.dataPath), "studio-result.json");
        File.WriteAllText(report, JsonUtility.ToJson(new Result
        {
            version = Application.unityVersion, renderers = renderers.Length,
            triangles = triangles, bounds = bounds.size
        }, true));
    }
}
