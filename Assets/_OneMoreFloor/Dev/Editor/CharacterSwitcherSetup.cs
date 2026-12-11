using System.Linq;
using OneMoreFloor.EditorTools;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace OneMoreFloor.Dev
{
    /// <summary>
    /// Builds the character switcher scene (<see cref="ScenePath"/>): a small photo studio (ground disc, key, fill
    /// and rim lights), the camera, and the <see cref="CharacterSwitcher"/> wired to the character catalog and the
    /// Starter Assets' idle, walk, run and jump clips. Remakes the catalog first, so after re-exporting the
    /// characters this one menu brings everything up to date.
    /// </summary>
    public static class CharacterSwitcherSetup
    {
        public const string ScenePath = "Assets/_OneMoreFloor/Dev/Scenes/CharacterSwitcher.unity";
        private const string Anims = "Assets/Starter Assets/Runtime/ThirdPersonController/Character/Animations/";
        private static readonly string[] Clips =
            { "Stand--Idle.anim.fbx", "Locomotion--Walk_N.anim.fbx", "Locomotion--Run_N.anim.fbx", "Jump--Jump.anim.fbx" };

        [MenuItem("OneMoreFloor/Setup/Character Switcher Scene")]
        public static void Build()
        {
            // The scene first: opening a scene unloads assets nothing references, which would drop the catalog.
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var catalog = CharacterSetup.MakeCatalog();

            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.62f, 0.66f, 0.74f);
            RenderSettings.ambientEquatorColor = new Color(0.44f, 0.44f, 0.46f);
            RenderSettings.ambientGroundColor = new Color(0.24f, 0.22f, 0.21f);

            var camGo = new GameObject("Main Camera", typeof(Camera), typeof(AudioListener)) { tag = "MainCamera" };
            var cam = camGo.GetComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.20f, 0.22f, 0.26f);
            cam.fieldOfView = 30f;
            cam.nearClipPlane = 0.05f;
            camGo.transform.SetPositionAndRotation(new Vector3(0, 1.2f, 3.2f), Quaternion.Euler(8, 180, 0));

            Light("Key light", new Vector3(38, 150, 0), 1.7f, new Color(1f, 0.96f, 0.9f), LightShadows.Soft);
            Light("Fill light", new Vector3(20, 235, 0), 0.55f, new Color(0.8f, 0.87f, 1f), LightShadows.None);
            Light("Rim light", new Vector3(25, 10, 0), 1.1f, new Color(0.95f, 0.95f, 1f), LightShadows.None);

            var ground = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            ground.name = "Ground";
            ground.transform.localScale = new Vector3(7f, 0.01f, 7f);
            ground.transform.position = new Vector3(0, -0.01f, 0);
            Object.DestroyImmediate(ground.GetComponent<Collider>());
            var groundMat = new Material(catalog.litShader) { name = "M_SwitcherGround" };
            groundMat.SetColor("_BaseColor", new Color(0.46f, 0.47f, 0.5f));
            groundMat.SetFloat("_Smoothness", 0.15f);
            ground.GetComponent<MeshRenderer>().sharedMaterial = groundMat;

            var switcher = new GameObject("CharacterSwitcher").AddComponent<CharacterSwitcher>();
            var so = new SerializedObject(switcher);
            so.FindProperty("catalog").objectReferenceValue = catalog;
            so.FindProperty("viewCamera").objectReferenceValue = cam;
            var clips = so.FindProperty("clips");
            clips.arraySize = Clips.Length;
            for (int i = 0; i < Clips.Length; i++)
                clips.GetArrayElementAtIndex(i).objectReferenceValue = AssetDatabase.LoadAllAssetsAtPath(Anims + Clips[i])
                    .OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview__"));
            so.ApplyModifiedPropertiesWithoutUndo();

            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(ScenePath));
            if (!EditorSceneManager.SaveScene(scene, ScenePath))
                throw new System.IO.IOException($"Couldn't save {ScenePath}");
            Debug.Log($"Character switcher scene saved: {ScenePath}");
        }

        private static void Light(string name, Vector3 euler, float intensity, Color colour, LightShadows shadows)
        {
            var light = new GameObject(name).AddComponent<Light>();
            light.type = LightType.Directional;
            light.transform.rotation = Quaternion.Euler(euler);
            light.intensity = intensity;
            light.color = colour;
            light.shadows = shadows;
        }
    }
}
