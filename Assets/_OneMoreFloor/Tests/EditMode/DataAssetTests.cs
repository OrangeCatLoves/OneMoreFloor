using NUnit.Framework;
using OneMoreFloor.Core;
using OneMoreFloor.Game;
using UnityEditor;
using UnityEngine;

namespace OneMoreFloor.Tests.EditMode
{
    public class DataAssetTests
    {
        private const string DataFolder = "Assets/_OneMoreFloor/Data/";

        // The owner tunes these assets, so this checks that their values are usable, not what they are.
        [Test]
        public void GameRulesAsset_ExistsWithUsableValues()
        {
            var rules = AssetDatabase.LoadAssetAtPath<GameRules>(DataFolder + "GameRules.asset");

            Assert.That(rules, Is.Not.Null);
            Assert.That(rules.HeartsPerPlayer, Is.GreaterThanOrEqualTo(1));
            Assert.That(rules.ElevatorRideSeconds, Is.GreaterThanOrEqualTo(0f));
            Assert.That(rules.IntroSeconds, Is.GreaterThanOrEqualTo(0f));
            Assert.That(rules.CountdownSeconds, Is.GreaterThanOrEqualTo(0f));
            Assert.That(rules.RespawnDelaySeconds, Is.GreaterThanOrEqualTo(0f));
        }

        // Owner, 4 Dec 2026: losing hearts plays a sound instead of showing "-1".
        [Test]
        public void RunSoundsAsset_HasAShortHeartLostSound()
        {
            var sounds = AssetDatabase.LoadAssetAtPath<RunSounds>(DataFolder + "RunSounds.asset");

            Assert.That(sounds, Is.Not.Null);
            Assert.That(sounds.HeartLost, Is.Not.Null, "RunSounds needs a heart-lost sound (OneMoreFloor > Setup > Run and Trivia Floor sets one).");
            Assert.That(sounds.HeartLost.length, Is.InRange(0.1f, 2f), "A heart-lost cue should be short.");
            Assert.That(sounds.HeartLostVolume, Is.GreaterThan(0f));
            Assert.That(sounds.FloorCleared, Is.Not.Null, "RunSounds needs a floor-cleared cheer.");
            Assert.That(sounds.GameOver, Is.Not.Null, "RunSounds needs a game-over sting.");
        }

        // Owner, 4 Dec 2026: applause, a right-answer sting, button presses and music (a wrong answer uses the heart-lost sound).
        [Test]
        public void TriviaSoundsAsset_HasEverySound()
        {
            var trivia = AssetDatabase.LoadAssetAtPath<OneMoreFloor.Floors.Trivia.TriviaSettings>(DataFolder + "Floors/TriviaSettings.asset");
            Assert.That(trivia, Is.Not.Null);
            var sounds = trivia.Sounds;
            Assert.That(sounds, Is.Not.Null, "Trivia's settings need its sounds (OneMoreFloor > Setup > Run and Trivia Floor).");
            Assert.That(sounds.AnswerRight, Is.Not.Null);
            Assert.That(sounds.Applause, Is.Not.Null);
            Assert.That(sounds.AskAgain, Is.Not.Null);
            Assert.That(sounds.ButtonPress, Is.Not.Null);
            Assert.That(sounds.Music, Is.Not.Null);
            Assert.That(sounds.Music.length, Is.GreaterThan(10f), "The music is a loop, not a sting.");
            Assert.That(sounds.ButtonPress.length, Is.LessThan(1f), "A button press is short.");
        }

        // A networked prefab rebuilt by a setup step needs FishNet's refresh, or starting a run fails (4 Dec 2026).
        [Test]
        public void EveryNetworkedPrefab_HasItsAssetPathHash()
        {
            var missing = new System.Collections.Generic.List<string>();
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", new[] { "Assets/_OneMoreFloor" }))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                var network = prefab != null ? prefab.GetComponent<FishNet.Object.NetworkObject>() : null;
                if (network != null && network.AssetPathHash == 0)
                    missing.Add(path);
            }
            Assert.That(missing, Is.Empty, "Run Tools > Fish-Networking > Utility > Refresh Default Prefabs for: " + string.Join(", ", missing));
        }

        [Test]
        public void DirectorSettingsAsset_ExistsWithUsableValues()
        {
            var settings = AssetDatabase.LoadAssetAtPath<DirectorSettings>(DataFolder + "DirectorSettings.asset");

            Assert.That(settings, Is.Not.Null);
            Assert.DoesNotThrow(() => settings.ToRules());
        }

        [Test]
        public void NewAssets_StartWithTheDefaultsFromTheDesign()
        {
            var gameRules = ScriptableObject.CreateInstance<GameRules>();
            var director = ScriptableObject.CreateInstance<DirectorSettings>();

            try
            {
                DirectorRules rules = director.ToRules();

                Assert.That(gameRules.HeartsPerPlayer, Is.EqualTo(10));
                Assert.That(rules.FloorsPerDifficultyLevel, Is.EqualTo(5));
                Assert.That(rules.TierStartFloors, Is.EqualTo(new[] { 1, 11, 21 }));
            }
            finally
            {
                Object.DestroyImmediate(gameRules);
                Object.DestroyImmediate(director);
            }
        }
    }
}
