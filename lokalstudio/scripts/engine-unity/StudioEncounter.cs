using System;
using System.Collections;
using System.IO;
using UnityEngine;

public class StudioEncounter : MonoBehaviour
{
    [Serializable] public class Key { public int frame; public float x; }
    [Serializable] public class Part {
        public string name, shape;
        public float[] position, size, color;
        public Key[] motion;
    }
    [Serializable] public class Shot {
        public int start; public float[] pos, aim; public float fov; public Key[] reaction;
    }
    [Serializable] public class Score {
        public int fps, length, width, height;
        public Part[] parts;
        public Shot[] cameras;
    }
    public Material surface;
    static Vector3 Coord(float[] p) { return new Vector3(p[0],p[2],p[1]); }
    static float Position(Key[] keys, int frame, float initial) {
        if (keys==null || keys.Length==0) return initial;
        Key previous=keys[0];
        foreach (Key next in keys) {
            if (frame<=next.frame)
                return Mathf.Lerp(previous.x,next.x,Mathf.InverseLerp(previous.frame,next.frame,frame));
            previous=next;
        }
        return previous.x;
    }
    IEnumerator Start() {
        Score scene=JsonUtility.FromJson<Score>(Resources.Load<TextAsset>("score").text);
        Transform[] actors=new Transform[scene.parts.Length];
        GameObject prop=Resources.Load<GameObject>("StudioProp");
        for (int i=0;i<actors.Length;i++) {
            Part p=scene.parts[i];
            bool imported=p.name=="Ball" && prop!=null;
            GameObject obj=imported ? Instantiate(prop) :
                GameObject.CreatePrimitive(p.shape=="sphere"?PrimitiveType.Sphere:PrimitiveType.Cube);
            obj.name=p.name;
            actors[i]=obj.transform;
            actors[i].position=Coord(p.position);
            Vector3 scale=Coord(p.size);
            if (imported) {
                var meshes=obj.GetComponentsInChildren<Renderer>();
                Bounds bounds=meshes[0].bounds;
                foreach (var mesh in meshes) bounds.Encapsulate(mesh.bounds);
                float diameter=Mathf.Max(bounds.size.x,bounds.size.y,bounds.size.z);
                scale=Vector3.Scale(actors[i].localScale,scale)/diameter;
            }
            actors[i].localScale=scale;
            var material = new Material(surface);
            material.color=new Color(p.color[0],p.color[1],p.color[2]);
            foreach (Renderer renderer in obj.GetComponentsInChildren<Renderer>()) renderer.sharedMaterial=material;
            if (p.name=="Ball" && prop!=null)
                Debug.Log("Imported prop vertices "+obj.GetComponentInChildren<MeshFilter>().sharedMesh.vertexCount);
        }
        Camera camera=new GameObject("Camera").AddComponent<Camera>();
        camera.clearFlags=CameraClearFlags.SolidColor;
        camera.backgroundColor=new Color(.07f,.10f,.16f);
        camera.gameObject.AddComponent<AudioListener>();
        AudioSource audioSource=camera.gameObject.AddComponent<AudioSource>();
        audioSource.clip=Resources.Load<AudioClip>("cue");
        audioSource.loop=true;
        audioSource.Play();
        Light key=new GameObject("Key").AddComponent<Light>();
        key.type=LightType.Directional;
        key.transform.rotation=Quaternion.Euler(40,-25,0);
        key.intensity=1.1f;
        RenderSettings.ambientMode=UnityEngine.Rendering.AmbientMode.Flat;
        RenderSettings.ambientLight=Color.gray;
        string[] args=Environment.GetCommandLineArgs();
        int flag=Array.IndexOf(args,"-studio-capture");
        string directory=flag<0?null:args[flag+1];
        RenderTexture buffer=null;
        Texture2D pixels=null;
        if (directory!=null) {
            Directory.CreateDirectory(directory);
            buffer=new RenderTexture(scene.width,scene.height,24);
            camera.targetTexture=buffer;
            pixels=new Texture2D(scene.width,scene.height,TextureFormat.RGB24,false);
        }
        int frame=0;
        double started=Time.realtimeSinceStartupAsDouble;
        while (true) {
            if (directory==null)
                frame=(int)((Time.realtimeSinceStartupAsDouble-started)*scene.fps)%scene.length;
            foreach (Shot shot in scene.cameras) {
                if (frame<shot.start) break;
                camera.transform.position=Coord(shot.pos);
                camera.transform.LookAt(Coord(shot.aim));
                camera.transform.position+=Vector3.right*Position(shot.reaction,frame,0);
                camera.fieldOfView=shot.fov;
            }
            for (int i=0;i<actors.Length;i++) {
                Part p=scene.parts[i];
                Vector3 pos=actors[i].position; pos.x=Position(p.motion,frame,p.position[0]); actors[i].position=pos;
            }
            if (directory!=null) {
                camera.Render();
                RenderTexture.active=buffer;
                pixels.ReadPixels(new Rect(0,0,scene.width,scene.height),0,0);
                pixels.Apply();
                RenderTexture.active=null;
                File.WriteAllBytes(Path.Combine(directory,"clip_"+frame.ToString("D4")+".png"),pixels.EncodeToPNG());
                if (++frame==scene.length) {
                    Debug.Log("Studio capture complete, "+frame+" frames. Audio samples "+audioSource.clip.samples);
                    Application.Quit(0);
                    yield break;
                }
            }
            yield return null;
        }
    }
}
