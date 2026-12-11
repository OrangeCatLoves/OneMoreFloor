using System;
using System.Collections.Generic;
using UnityEngine;

namespace OneMoreFloor.Game.Characters
{
    /// <summary>What one character wears: a body, its colours and one item (or none) per slot.</summary>
    [Serializable]
    public sealed class CharacterLook
    {
        public string body = "Athletic";
        public int skinTone = -1;      // -1: the body's default
        public int hairColour = -1;
        public string hat = "";
        public string scarf = "";
        public string shirt = "";
        public string pants = "";
        public string pet = "";

        public string Get(GearSlot slot) => slot switch
        {
            GearSlot.Hat => hat,
            GearSlot.Scarf => scarf,
            GearSlot.Shirt => shirt,
            GearSlot.Pants => pants,
            _ => pet,
        };

        public void Set(GearSlot slot, string item)
        {
            item ??= "";
            switch (slot)
            {
                case GearSlot.Hat: hat = item; break;
                case GearSlot.Scarf: scarf = item; break;
                case GearSlot.Shirt: shirt = item; break;
                case GearSlot.Pants: pants = item; break;
                default: pet = item; break;
            }
        }

        public CharacterLook Clone() => (CharacterLook)MemberwiseClone();
    }

    /// <summary>
    /// Builds a character from a <see cref="CharacterLook"/> under this object: the body (a Humanoid, so any
    /// Humanoid animation plays on it), its gear and its pet.
    /// <para>How gear fits every body: each item was modelled once on the shared body template, so it carries a
    /// blendshape per body (set to 100 for the body worn), its bones are the body's bones (matched by name), and
    /// clothes cover the body faces they hide (those aren't drawn, so skin can't poke through). Hats swap the
    /// hairstyle for one trimmed to fit under them. Pets follow an anchor bone.</para>
    /// </summary>
    public sealed class CharacterBuilder : MonoBehaviour
    {
        [SerializeField] private MannequinCatalog catalog;
        [SerializeField] private CharacterLook look = new CharacterLook();
        [Tooltip("Optional: the Animator Controller the body plays.")]
        [SerializeField] private RuntimeAnimatorController controller;
        [SerializeField] private bool buildOnStart = true;

        private static readonly int BaseMap = Shader.PropertyToID("_BaseMap");
        private static readonly int BaseColor = Shader.PropertyToID("_BaseColor");
        private static readonly int Smoothness = Shader.PropertyToID("_Smoothness");
        private static readonly int Metallic = Shader.PropertyToID("_Metallic");
        private static readonly int EmissionColor = Shader.PropertyToID("_EmissionColor");

        private readonly List<UnityEngine.Object> owned = new List<UnityEngine.Object>();
        private readonly Dictionary<string, Material> materials = new Dictionary<string, Material>();
        private readonly Dictionary<GearSlot, GameObject> worn = new Dictionary<GearSlot, GameObject>();

        public MannequinCatalog Catalog { get => catalog; set => catalog = value; }
        public CharacterLook Look => look;
        public GameObject Body { get; private set; }
        public Animator Animator { get; private set; }
        public RuntimeAnimatorController Controller { get => controller; set => controller = value; }

        /// <summary>The worn item's object for a slot, or null.</summary>
        public GameObject Worn(GearSlot slot) => worn.TryGetValue(slot, out var go) ? go : null;

        private void Start()
        {
            if (buildOnStart && Body == null)
                Build(look);
        }

        private void OnDestroy()
        {
            Clear();
            foreach (var mat in materials.Values)
                Destroy(mat);
            materials.Clear();
            owned.Clear();
        }

        public void Build(CharacterLook newLook)
        {
            if (catalog == null)
                throw new InvalidOperationException("CharacterBuilder needs a MannequinCatalog.");
            look = newLook.Clone();
            Clear();
            var body = catalog.bodies[Mathf.Max(0, catalog.BodyIndex(look.body))];
            look.body = body.name;
            Body = Instantiate(body.prefab, transform, false);
            Body.name = body.name;
            Animator = Body.GetComponent<Animator>();
            Body.AddComponent<AnimationEventSink>();
            if (Animator != null)
            {
                Animator.runtimeAnimatorController = controller;
                Animator.applyRootMotion = false;
                Animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            }
            foreach (GearSlot slot in Enum.GetValues(typeof(GearSlot)))
            {
                var item = catalog.Item(look.Get(slot));
                if (item == null || item.slot != slot)
                    look.Set(slot, "");
                else
                    worn[slot] = slot == GearSlot.Pet ? AddPet(item, body) : AddGear(item, body);
            }
            ApplyBodyParts(body);
            ApplyColours();
        }

        /// <summary>Change the colours only (no rebuild).</summary>
        public void SetColours(int skinTone, int hairColour)
        {
            look.skinTone = skinTone;
            look.hairColour = hairColour;
            ApplyColours();
        }

        public int SkinTone => look.skinTone >= 0 ? look.skinTone : CurrentBody.skinTone;
        public int HairColour => look.hairColour >= 0 ? look.hairColour : CurrentBody.hairColour;
        private MannequinCatalog.BodyEntry CurrentBody => catalog.bodies[Mathf.Max(0, catalog.BodyIndex(look.body))];

        private GameObject AddGear(MannequinCatalog.ItemEntry item, MannequinCatalog.BodyEntry body)
        {
            var bones = new Dictionary<string, Transform>();
            var bodyMesh = FindRenderer(Body, "Body");
            foreach (var bone in bodyMesh.bones)
                bones[bone.name] = bone;
            var go = new GameObject(item.name);
            go.transform.SetParent(Body.transform, false);
            var source = item.prefab;
            foreach (var src in source.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var part = new GameObject(src.name);
                part.transform.SetParent(go.transform, false);
                var smr = part.AddComponent<SkinnedMeshRenderer>();
                var mesh = Instantiate(src.sharedMesh);
                mesh.name = src.sharedMesh.name;
                owned.Add(mesh);
                // Same bones, in the item's order, taken from the body; and the body's bind poses for them, so the
                // item follows the body's skeleton exactly (the item's own skeleton is the reference body's).
                var mapped = new Transform[src.bones.Length];
                var bind = new Matrix4x4[src.bones.Length];
                var bodyBind = bodyMesh.sharedMesh.bindposes;
                for (int i = 0; i < src.bones.Length; i++)
                {
                    if (!bones.TryGetValue(src.bones[i].name, out mapped[i]))
                        throw new InvalidOperationException($"{item.name}: the body has no bone {src.bones[i].name}");
                    bind[i] = bodyBind[Array.IndexOf(bodyMesh.bones, mapped[i])];
                }
                mesh.bindposes = bind;
                smr.sharedMesh = mesh;
                smr.bones = mapped;
                smr.rootBone = bodyMesh.rootBone;
                smr.updateWhenOffscreen = true;
                int shape = mesh.GetBlendShapeIndex(body.name);
                if (shape >= 0)
                    smr.SetBlendShapeWeight(shape, 100f);
                smr.sharedMaterial = PieceMaterial(src.name);
            }
            return go;
        }

        private GameObject AddPet(MannequinCatalog.ItemEntry item, MannequinCatalog.BodyEntry body)
        {
            var anchor = Array.Find(body.anchors, a => a.name == item.anchor);
            var go = Instantiate(item.prefab);
            go.name = item.name;
            if (anchor == null)
            {
                go.transform.SetParent(Body.transform, false);
                return go;
            }
            var bone = FindDeep(Body.transform, anchor.bone);
            // The anchor's rest position is in the character's space; keep it relative to the bone from now on.
            go.transform.SetParent(bone, true);
            go.transform.position = Body.transform.TransformPoint(anchor.position);
            go.transform.rotation = Body.transform.rotation;
            foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                r.sharedMaterial = PieceMaterial(r.name);
                r.updateWhenOffscreen = true;
            }
            var motion = go.AddComponent<PetMotion>();
            motion.Setup(item.name);
            return go;
        }

        /// <summary>Hairstyle, trunks and the body's hidden faces, from what's worn.</summary>
        private void ApplyBodyParts(MannequinCatalog.BodyEntry body)
        {
            var hat = catalog.Item(look.hat);
            string hair = hat != null && !string.IsNullOrEmpty(hat.hair) ? hat.hair : "Hair";
            foreach (var r in Body.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (r.name.StartsWith("Hair", StringComparison.Ordinal))
                    r.gameObject.SetActive(r.name == hair);
                else if (r.name == "Trunks")
                    r.gameObject.SetActive(string.IsNullOrEmpty(look.pants));
                r.updateWhenOffscreen = true;
            }
            var hidden = new HashSet<int>();
            foreach (var slot in new[] { GearSlot.Shirt, GearSlot.Pants })
            {
                var item = catalog.Item(look.Get(slot));
                if (item != null)
                    hidden.UnionWith(item.hidden);
            }
            var bodyRenderer = FindRenderer(Body, "Body");
            if (hidden.Count > 0)
            {
                var mesh = Instantiate(bodyRenderer.sharedMesh);
                mesh.name = bodyRenderer.sharedMesh.name;
                owned.Add(mesh);
                mesh.SetTriangles(VisibleTriangles(mesh, hidden), 0);
                bodyRenderer.sharedMesh = mesh;
            }
        }

        /// <summary>The triangles of the body's mesh that aren't fully covered: a triangle is hidden when all three
        /// of its corners are template vertices in <paramref name="hidden"/> (the template id is UV set 2's u).</summary>
        public static int[] VisibleTriangles(Mesh mesh, HashSet<int> hidden)
        {
            var ids = new List<Vector2>();
            mesh.GetUVs(1, ids);
            var tris = mesh.GetTriangles(0);
            var keep = new List<int>(tris.Length);
            for (int t = 0; t < tris.Length; t += 3)
            {
                bool covered = true;
                for (int k = 0; k < 3 && covered; k++)
                    covered = hidden.Contains(Mathf.RoundToInt(ids[tris[t + k]].x));
                if (!covered)
                {
                    keep.Add(tris[t]);
                    keep.Add(tris[t + 1]);
                    keep.Add(tris[t + 2]);
                }
            }
            return keep.ToArray();
        }

        private void ApplyColours()
        {
            if (Body == null)
                return;
            var body = CurrentBody;
            var skin = catalog.skinTones[Mathf.Clamp(SkinTone, 0, catalog.skinTones.Length - 1)];
            var hair = catalog.hairColours[Mathf.Clamp(HairColour, 0, catalog.hairColours.Length - 1)];
            var skinMat = Owned("Skin", body.skinTexture, skin, 0.35f);
            var hairMat = Owned("Hair", null, hair, 0.35f);
            var eyeMat = Owned("Eye", body.eyeTexture, Color.white, 0.9f);
            var shoeMat = Owned("Shoes", body.shoeTexture, Color.white, 0.3f);
            var trunkMat = Owned("Trunks", null, new Color(0.06f, 0.06f, 0.07f), 0.15f);
            foreach (var r in Body.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (r.transform.parent != Body.transform)
                    continue;                                     // gear and pets have their own
                r.sharedMaterial = r.name switch
                {
                    "Body" or "Face" => skinMat,
                    "Eyes" => eyeMat,
                    "Shoes" => shoeMat,
                    "Trunks" => trunkMat,
                    _ => hairMat,                                 // Hair*, Beard, Brows
                };
            }
        }

        private Material Owned(string key, Texture texture, Color colour, float smoothness)
        {
            if (!materials.TryGetValue(key, out var mat))
            {
                mat = new Material(catalog.litShader) { name = "M_Mannequin_" + key };
                materials[key] = mat;
                owned.Add(mat);
            }
            if (texture != null)
                mat.SetTexture(BaseMap, texture);
            mat.SetColor(BaseColor, colour);
            mat.SetFloat(Smoothness, smoothness);
            return mat;
        }

        private Material PieceMaterial(string piece)
        {
            var key = "Piece:" + piece;
            if (materials.TryGetValue(key, out var mat))
                return mat;
            var spec = catalog.Material(piece);
            mat = new Material(catalog.litShader) { name = "M_Gear_" + piece };
            if (spec != null)
            {
                if (spec.texture != null)
                    mat.SetTexture(BaseMap, spec.texture);
                mat.SetColor(BaseColor, spec.colour);
                mat.SetFloat(Smoothness, spec.smoothness);
                mat.SetFloat(Metallic, spec.metallic);
                if (spec.emissive)
                {
                    mat.EnableKeyword("_EMISSION");
                    mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                    mat.SetColor(EmissionColor, spec.emission);
                }
            }
            materials[key] = mat;
            owned.Add(mat);
            return mat;
        }

        private void Clear()
        {
            worn.Clear();
            if (Body != null)
                Destroy(Body);
            Body = null;
            Animator = null;
            foreach (var o in owned)
            {
                if (o is Material)
                    continue;                                     // materials are reused between builds
                Destroy(o);
            }
            owned.RemoveAll(o => !(o is Material));
        }

        private new static void Destroy(UnityEngine.Object o)
        {
            if (o == null)
                return;
            if (Application.isPlaying)
                UnityEngine.Object.Destroy(o);
            else
                DestroyImmediate(o);
        }

        public static SkinnedMeshRenderer FindRenderer(GameObject root, string name)
        {
            foreach (var r in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if (r.name == name)
                    return r;
            return null;
        }

        public static Transform FindDeep(Transform root, string name)
        {
            if (root.name == name)
                return root;
            foreach (Transform child in root)
            {
                var found = FindDeep(child, name);
                if (found != null)
                    return found;
            }
            return null;
        }
    }
}
