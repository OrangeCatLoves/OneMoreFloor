using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using OneMoreFloor.Game.Characters;
using UnityEditor;
using UnityEngine;

namespace OneMoreFloor.EditorTools
{
    /// <summary>
    /// Makes the <see cref="MannequinCatalog"/> (Assets/_OneMoreFloor/Data/MannequinCatalog.asset) from the Blender
    /// generator's MannequinData.json: the five bodies, every gear item and pet, their anchors, the body faces each
    /// item hides, and every part's material. Run it again after re-exporting the characters (it keeps the
    /// catalog's fit-check settings).
    /// </summary>
    public static class CharacterSetup
    {
        public const string CatalogPath = "Assets/_OneMoreFloor/Data/MannequinCatalog.asset";
        private const string DataPath = CharacterImportRules.Folder + "MannequinData.json";

        [MenuItem("OneMoreFloor/Setup/Character Catalog")]
        public static MannequinCatalog MakeCatalog()
        {
            var json = JObject.Parse(File.ReadAllText(DataPath));
            var catalog = AssetDatabase.LoadAssetAtPath<MannequinCatalog>(CatalogPath);
            if (catalog == null)
            {
                catalog = ScriptableObject.CreateInstance<MannequinCatalog>();
                AssetDatabase.CreateAsset(catalog, CatalogPath);
            }
            catalog.litShader = Shader.Find("Universal Render Pipeline/Lit");
            catalog.skinTones = json["skinTones"].Select(Colour).ToArray();
            catalog.hairColours = json["hairColours"].Select(Colour).ToArray();
            catalog.bodies = json["bodies"].Select(b => new MannequinCatalog.BodyEntry
            {
                name = (string)b["name"],
                prefab = Load<GameObject>((string)b["file"], "fbx"),
                skinTexture = Load<Texture2D>($"T_Mannequin_Skin_{b["name"]}", "png"),
                eyeTexture = Load<Texture2D>($"T_Mannequin_Eye_{b["name"]}", "png"),
                shoeTexture = Load<Texture2D>("T_Mannequin_ShoesSwatch", "png"),
                skinTone = (int)b["skinTone"],
                hairColour = (int)b["hairColour"],
                anchors = b["anchors"].Select(a => new MannequinCatalog.Anchor
                {
                    name = (string)a["name"],
                    bone = (string)a["bone"],
                    position = Vector(a["position"]),
                }).ToArray(),
            }).ToArray();
            catalog.items = json["items"].Select(i => new MannequinCatalog.ItemEntry
            {
                name = (string)i["name"],
                slot = (GearSlot)Enum.Parse(typeof(GearSlot), (string)i["slot"]),
                prefab = Load<GameObject>((string)i["file"], "fbx"),
                pieces = i["pieces"].Select(p => (string)p).ToArray(),
                hidden = i["hidden"].Select(h => (int)h).ToArray(),
                hair = (string)i["hair"] ?? "",
                anchor = (string)i["anchor"] ?? "",
                copyWeights = (bool)i["copyWeights"],
            }).ToArray();
            catalog.materials = json["materials"].Select(m =>
            {
                var emission = m["emission"];
                bool emissive = emission != null && emission.Type == JTokenType.Array;
                return new MannequinCatalog.MaterialEntry
                {
                    piece = (string)m["piece"],
                    texture = Load<Texture2D>((string)m["texture"], "png"),
                    colour = Colour(m["colour"]),
                    smoothness = (float)m["smoothness"],
                    metallic = (float)m["metallic"],
                    emissive = emissive,
                    emission = emissive ? Colour(emission) * 3f : Color.black,
                };
            }).ToArray();
            EditorUtility.SetDirty(catalog);
            AssetDatabase.SaveAssets();
            Debug.Log($"Character catalog: {catalog.bodies.Length} bodies, {catalog.items.Length} items, " +
                      $"{catalog.materials.Length} materials -> {CatalogPath}");
            return catalog;
        }

        /// <summary>An asset under the characters folder, by file name.</summary>
        private static T Load<T>(string name, string extension) where T : UnityEngine.Object
        {
            foreach (var guid in AssetDatabase.FindAssets(name, new[] { CharacterImportRules.Folder.TrimEnd('/') }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                if (Path.GetFileName(path) == $"{name}.{extension}")
                    return AssetDatabase.LoadAssetAtPath<T>(path);
            }
            throw new FileNotFoundException($"Character asset {name}.{extension} not found under {CharacterImportRules.Folder}");
        }

        /// <summary>The generator writes sRGB colours, as the materials' colour pickers show them.</summary>
        private static Color Colour(JToken rgb) => new Color((float)rgb[0], (float)rgb[1], (float)rgb[2]);

        private static Vector3 Vector(JToken xyz) => new Vector3((float)xyz[0], (float)xyz[1], (float)xyz[2]);
    }
}
