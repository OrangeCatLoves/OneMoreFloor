using System;
using UnityEngine;

namespace OneMoreFloor.Game.Characters
{
    /// <summary>The five gear slots. A look has at most one item in each.</summary>
    public enum GearSlot
    {
        Hat,
        Scarf,
        Shirt,
        Pants,
        Pet,
    }

    /// <summary>
    /// Everything the character builder needs: the five bodies, the gear and pets, how each mesh part is painted,
    /// and the skin-tone and hair-colour palettes. Made from MannequinData.json (written by the Blender generator,
    /// tools/blender/mannequins) by OneMoreFloor > Setup > Characters; edit the palettes here or in the generator.
    /// </summary>
    [CreateAssetMenu(menuName = "OneMoreFloor/Mannequin Catalog", fileName = "MannequinCatalog")]
    public sealed class MannequinCatalog : ScriptableObject
    {
        [Tooltip("URP Lit: the material templates below use it.")]
        public Shader litShader;

        [Header("Material templates (made by the character setup)")]
        [Tooltip("Skin: base map x skin tone, smoothness from the base map's alpha, and the stubble mask (Lit's detail " +
                 "mask) turning it to the hair colour. The builder copies the templates, so a build keeps their shader variants.")]
        public Material skinMaterial;
        [Tooltip("Textured parts with their smoothness in the base map's alpha: hair, brows, beard, sneakers.")]
        public Material glossMapMaterial;
        [Tooltip("Plain Lit: eyes, lashes, trunks and most gear.")]
        public Material plainMaterial;
        [Tooltip("Lit with emission: glowing pet parts.")]
        public Material emissiveMaterial;

        [Header("Body materials (from the generator, tools/blender/mannequins)")]
        [Tooltip("Smoothness at full strength: the skin texture's alpha scales it (lips shinier, stubble duller).")]
        [Range(0, 1)] public float skinSmoothness = 0.6f;
        [Tooltip("Smoothness at full strength: the hair texture's alpha scales it.")]
        [Range(0, 1)] public float hairSmoothness = 0.75f;
        [Tooltip("Smoothness at full strength: the sneaker texture's alpha scales it.")]
        [Range(0, 1)] public float shoeSmoothness = 1f;
        [Range(0, 1)] public float eyeSmoothness = 0.92f;
        public Color lashColour = new Color(0.15f, 0.13f, 0.12f);
        [Range(0, 1)] public float lashSmoothness = 0.4f;
        public Color trunksColour = new Color(0.06f, 0.06f, 0.07f);
        [Range(0, 1)] public float trunksSmoothness = 0.2f;
        public Color[] skinTones = Array.Empty<Color>();
        public Color[] hairColours = Array.Empty<Color>();
        public BodyEntry[] bodies = Array.Empty<BodyEntry>();
        public ItemEntry[] items = Array.Empty<ItemEntry>();
        public MaterialEntry[] materials = Array.Empty<MaterialEntry>();

        [Header("Fit check (the switcher's Check fit, and the tests)")]
        [Tooltip("How far (mm) an item may sink into visible skin, or one layer into the layer above, before it counts.")]
        public float clipToleranceMm = 2f;
        [Tooltip("How far (mm) clothes may fold into the body where the skin under them is hidden, before it counts as a bad bend.")]
        public float jointDepthMm = 15f;
        [Tooltip("How much an edge may stretch or squash (times its rest length) before it counts.")]
        public float stretchLimit = 2.2f;
        [Tooltip("Clips touching up to this many vertices are small contacts (checked by eye on 11 Dec 2026: hidden under " +
                 "a collar or behind the item itself). The tests fail on more.")]
        public int maxContactVertices = 10;

        [Serializable]
        public sealed class BodyEntry
        {
            public string name;
            public GameObject prefab;
            [Tooltip("The skin's tint (x the skin tone), smoothness in the alpha.")]
            public Texture2D skinTexture;
            [Tooltip("Where the skin turns to the hair colour (stubble, the beard's base, faded sides), in the alpha.")]
            public Texture2D stubbleTexture;
            [Tooltip("Hair, brows and beard (x the hair colour), smoothness in the alpha.")]
            public Texture2D hairTexture;
            public Texture2D eyeTexture;
            [Tooltip("The sneakers, painted for this body's pair; smoothness in the alpha.")]
            public Texture2D shoeTexture;
            [Tooltip("Body-template vertices well inside the trunks: not drawn while the trunks are worn (no pants).")]
            public int[] trunksHidden = Array.Empty<int>();
            [Tooltip("Index into the catalog's skin tones: this body's default.")]
            public int skinTone;
            [Tooltip("Index into the catalog's hair colours: this body's default.")]
            public int hairColour;
            public Anchor[] anchors = Array.Empty<Anchor>();
        }

        /// <summary>A point that follows a bone (pets sit on these): its position is in the character's space at rest.</summary>
        [Serializable]
        public sealed class Anchor
        {
            public string name;
            public string bone;
            public Vector3 position;
        }

        [Serializable]
        public sealed class ItemEntry
        {
            public string name;
            public GearSlot slot;
            public GameObject prefab;
            public string[] pieces = Array.Empty<string>();
            [Tooltip("Body-template vertices this item covers: body faces with all three corners listed aren't drawn.")]
            public int[] hidden = Array.Empty<int>();
            [Tooltip("Hats: the body's hairstyle to show under this hat (Hair_<Hat>).")]
            public string hair = "";
            [Tooltip("Pets: the anchor they sit on.")]
            public string anchor = "";
            [Tooltip("Take each vertex's skin weights from the body vertex under it (clothes, scarves).")]
            public bool copyWeights;
        }

        [Serializable]
        public sealed class MaterialEntry
        {
            public string piece;
            public Texture2D texture;
            public Color colour = Color.white;
            [Range(0, 1)] public float smoothness = 0.2f;
            [Range(0, 1)] public float metallic;
            public bool emissive;
            [ColorUsage(false, true)] public Color emission = Color.black;
        }

        public int BodyIndex(string bodyName) => Array.FindIndex(bodies, b => b.name == bodyName);

        public ItemEntry Item(string itemName) =>
            string.IsNullOrEmpty(itemName) ? null : Array.Find(items, i => i.name == itemName);

        public MaterialEntry Material(string piece) => Array.Find(materials, m => m.piece == piece);
    }
}
