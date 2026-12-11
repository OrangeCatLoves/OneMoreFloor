using System.Collections;
using System.Linq;
using NUnit.Framework;
using OneMoreFloor.Dev;
using OneMoreFloor.Game.Characters;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace OneMoreFloor.Tests.PlayMode
{
    /// <summary>
    /// The character switcher scene: it opens on a character, every row's arrows work for every body and item
    /// with no errors, the lineup shows all five, and the fit check finds no clipping in the idle and walk animations.
    /// </summary>
    public sealed class CharacterSwitcherTests
    {
        private const string ScenePath = "Assets/_OneMoreFloor/Dev/Scenes/CharacterSwitcher.unity";

        private static IEnumerator Open()
        {
            EditorSceneManager.LoadSceneInPlayMode(ScenePath, new LoadSceneParameters(LoadSceneMode.Single));
            for (int i = 0; i < 300 && (Object.FindAnyObjectByType<CharacterSwitcher>()?.Builders.Count ?? 0) == 0; i++)
                yield return null;
        }

        [UnityTest]
        public IEnumerator EveryRowWorksForEveryBody()
        {
            yield return Open();
            var sw = Object.FindAnyObjectByType<CharacterSwitcher>();
            Assert.That(sw, Is.Not.Null);
            Assert.That(sw.Builders.Count, Is.EqualTo(1));
            for (int b = 0; b < sw.Catalog.bodies.Length; b++)
            {
                foreach (var row in new[] { "hat", "scarf", "shirt", "pants", "pet" })
                {
                    int options = sw.Catalog.items.Count(i => i.slot.ToString().ToLowerInvariant() == row) + 1;
                    for (int k = 0; k < options; k++)
                    {
                        sw.Step(row, +1);
                        yield return null;
                    }
                }
                sw.Step("skin", +1);
                sw.Step("hair", -1);
                sw.Step("anim", +1);
                sw.Step("body", +1);
                yield return null;
            }
            sw.ToggleLineup();
            yield return null;
            Assert.That(sw.Builders.Count, Is.EqualTo(5));
            Assert.That(sw.Builders.Select(x => x.Look.body).Distinct().Count(), Is.EqualTo(5));
            sw.ToggleLineup();
            yield return null;
            LogAssert.NoUnexpectedReceived();
        }

        [UnityTest]
        public IEnumerator OutfitsDontClipWhileIdleOrWalking()
        {
            yield return Open();
            var sw = Object.FindAnyObjectByType<CharacterSwitcher>();
            var clips = Resources.FindObjectsOfTypeAll<AnimationClip>();
            var idle = clips.First(c => c.name == "Idle");
            var walk = clips.First(c => c.name == "Walk_N");
            var poses = FitPose.Sampled(idle, 3).Concat(FitPose.Sampled(walk, 4)).ToList();
            var outfits = new[]
            {
                new[] { "Tee", "Jeans", "Beanie", "Striped" },
                new[] { "Sweater", "Cargo", "Cap", "ChunkyWrap" },
                new[] { "ButtonUp", "Shorts", "Bucket", "Bandana" },
            };
            var problems = new System.Collections.Generic.List<string>();
            foreach (var body in sw.Catalog.bodies)
                foreach (var o in outfits)
                {
                    var look = sw.Look;
                    look.body = body.name;
                    look.shirt = o[0]; look.pants = o[1]; look.hat = o[2]; look.scarf = o[3]; look.pet = "";
                    sw.Rebuild();
                    yield return null;
                    var report = FitChecker.Check(sw.Builders[0], poses);
                    problems.AddRange(report.Worst().Where(i => (i.Kind == FitIssueKind.Clip || i.Kind == FitIssueKind.Layer) &&
                                    i.Vertices > sw.Catalog.maxContactVertices)
                        .Select(i => $"{body.name}: {i}"));
                }
            Assert.That(problems, Is.Empty, string.Join("\n", problems));
        }
    }
}
