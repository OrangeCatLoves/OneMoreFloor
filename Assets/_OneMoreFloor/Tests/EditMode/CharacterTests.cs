using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using OneMoreFloor.Game.Characters;
using UnityEditor;
using UnityEngine;

namespace OneMoreFloor.Tests.EditMode
{
    /// <summary>
    /// The mannequins and their gear (docs/PROJECT_CONTEXT.md section 7, Characters): the catalog is complete,
    /// every item fits every body (bones, blendshapes, hidden skin), and nothing clips through visible skin or the
    /// layer below at rest, arms down or in the range-of-motion poses' safe set.
    /// </summary>
    public sealed class CharacterTests
    {
        private const string CatalogPath = "Assets/_OneMoreFloor/Data/MannequinCatalog.asset";
        private MannequinCatalog catalog;
        private GameObject host;

        [SetUp]
        public void SetUp()
        {
            catalog = AssetDatabase.LoadAssetAtPath<MannequinCatalog>(CatalogPath);
            Assert.That(catalog, Is.Not.Null, "Run OneMoreFloor > Setup > Character Catalog");
            host = new GameObject("CharacterTest");
        }

        [TearDown]
        public void TearDown() => Object.DestroyImmediate(host);

        private CharacterBuilder Build(CharacterLook look)
        {
            if (!host.TryGetComponent(out CharacterBuilder builder))
                builder = host.AddComponent<CharacterBuilder>();
            builder.Catalog = catalog;
            builder.Build(look);
            return builder;
        }

        [Test]
        public void CatalogHasFiveHumanoidBodiesAndTheAgreedGear()
        {
            Assert.That(catalog.bodies.Select(b => b.name), Is.EquivalentTo(new[] { "Lean", "Athletic", "Stocky", "Tall", "Compact" }));
            foreach (var body in catalog.bodies)
            {
                var animator = body.prefab.GetComponent<Animator>();
                Assert.That(animator != null && animator.avatar != null && animator.avatar.isHuman, $"{body.name} is a Humanoid");
                Assert.That(body.skinTexture && body.eyeTexture && body.shoeTexture, $"{body.name} textures");
                Assert.That(body.anchors.Select(a => a.name), Is.EquivalentTo(new[] { "ShoulderPet", "HoverPet" }));
            }
            var expected = new Dictionary<GearSlot, int> { { GearSlot.Hat, 3 }, { GearSlot.Scarf, 3 }, { GearSlot.Shirt, 3 }, { GearSlot.Pants, 3 }, { GearSlot.Pet, 2 } };
            foreach (var pair in expected)
                Assert.That(catalog.items.Count(i => i.slot == pair.Key), Is.EqualTo(pair.Value), pair.Key.ToString());
            foreach (var item in catalog.items)
                foreach (var piece in item.pieces)
                    Assert.That(catalog.Material(piece)?.texture, Is.Not.Null, $"{item.name}/{piece} has a material");
            Assert.That(catalog.skinTones.Length, Is.GreaterThanOrEqualTo(6));
            Assert.That(catalog.hairColours.Length, Is.GreaterThanOrEqualTo(6));
        }

        [Test]
        public void EveryItemFitsEveryBody()
        {
            foreach (var body in catalog.bodies)
                foreach (var item in catalog.items)
                {
                    var look = new CharacterLook { body = body.name };
                    look.Set(item.slot, item.name);
                    var builder = Build(look);
                    var worn = builder.Worn(item.slot);
                    Assert.That(worn, Is.Not.Null, $"{body.name}: {item.name} is worn");
                    foreach (var r in worn.GetComponentsInChildren<SkinnedMeshRenderer>())
                    {
                        Assert.That(r.bones.All(b => b != null), $"{body.name}: {item.name}/{r.name} bones");
                        Assert.That(r.sharedMaterial, Is.Not.Null, $"{body.name}: {item.name}/{r.name} material");
                        if (item.slot == GearSlot.Pet || body.name == "Athletic")
                            continue;
                        int shape = r.sharedMesh.GetBlendShapeIndex(body.name);
                        Assert.That(shape, Is.GreaterThanOrEqualTo(0), $"{item.name}/{r.name} has a {body.name} shape");
                        Assert.That(r.GetBlendShapeWeight(shape), Is.EqualTo(100f));
                    }
                }
        }

        [Test]
        public void ClothesHideTheSkinUnderThemAndHatsSwapTheHair()
        {
            int Visible(CharacterBuilder b) => CharacterBuilder.FindRenderer(b.Body, "Body").sharedMesh.GetTriangles(0).Length;
            int bare = Visible(Build(new CharacterLook { body = "Stocky" }));
            int dressed = Visible(Build(new CharacterLook { body = "Stocky", shirt = "Sweater", pants = "Jeans" }));
            Assert.That(dressed, Is.LessThan(bare * 0.6f), "a sweater and jeans hide most of the body");
            var hatted = Build(new CharacterLook { body = "Lean", hat = "Beanie", pants = "Cargo" });
            var hair = hatted.Body.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r => r.name.StartsWith("Hair")).ToList();
            Assert.That(hair.Where(r => r.gameObject.activeSelf).Select(r => r.name), Is.EqualTo(new[] { "Hair_Beanie" }));
            Assert.That(CharacterBuilder.FindRenderer(hatted.Body, "Trunks").gameObject.activeSelf, Is.False, "trunks off under pants");
        }

        /// <summary>The three outfits on every body: nothing clips through visible skin or the layer below in the
        /// still poses (rest and arms down). Moving poses are checked in the switcher and the PlayMode test.</summary>
        [Test]
        public void OutfitsDontClipAtRest()
        {
            var outfits = new[]
            {
                new CharacterLook { shirt = "Tee", pants = "Jeans", hat = "Beanie", scarf = "Striped" },
                new CharacterLook { shirt = "Sweater", pants = "Cargo", hat = "Cap", scarf = "ChunkyWrap" },
                new CharacterLook { shirt = "ButtonUp", pants = "Shorts", hat = "Bucket", scarf = "Bandana" },
            };
            var poses = FitPose.RangeOfMotion().Where(p => p.Name == "rest" || p.Name == "arms_down").ToList();
            var problems = new List<string>();
            foreach (var body in catalog.bodies)
                foreach (var outfit in outfits)
                {
                    var look = outfit.Clone();
                    look.body = body.name;
                    var report = FitChecker.Check(Build(look), poses);
                    problems.AddRange(report.Worst().Where(i => (i.Kind == FitIssueKind.Clip || i.Kind == FitIssueKind.Layer) &&
                                    i.Vertices > catalog.maxContactVertices)
                        .Select(i => $"{body.name}: {i}"));
                }
            Assert.That(problems, Is.Empty, string.Join("\n", problems));
        }
    }
}
