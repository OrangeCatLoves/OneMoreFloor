using OneMoreFloor.Core;
using UnityEngine;

namespace OneMoreFloor.Game
{
    /// <summary>
    /// Plays the run's sounds on each player's machine (RunManager adds it): the heart-lost sound whenever the
    /// team loses hearts, a cheer when a floor is cleared and a sting at game over. The sounds aren't placed in
    /// the room: everyone hears them the same way.
    /// </summary>
    public sealed class RunAudio : MonoBehaviour
    {
        private RunSounds _sounds;
        private AudioSource _source;
        private RunManager _subscribed;
        private RunPhase _phase;
        private bool _phaseKnown;

        /// <summary>How many of each sound this machine has started (tests read these).</summary>
        public int HeartSoundsPlayed { get; private set; }
        public int FloorClearedSounds { get; private set; }
        public int GameOverSounds { get; private set; }

        public void Use(RunSounds sounds) => _sounds = sounds;

        private void Awake()
        {
            _source = gameObject.AddComponent<AudioSource>();
            _source.playOnAwake = false;
            _source.spatialBlend = 0f;
        }

        private void Update()
        {
            RunManager run = RunManager.Instance;
            if (run != _subscribed)
            {
                if (_subscribed != null)
                    _subscribed.HeartsLost -= OnHeartsLost;
                if (run != null)
                    run.HeartsLost += OnHeartsLost;
                _subscribed = run;
                _phaseKnown = false;
            }
            if (run == null)
                return;

            // Phase changes, not the phase this machine first sees (a player joining then hears nothing).
            // Game over comes with the heart that ends the run (OnHeartsLost), not from the phase.
            RunPhase phase = run.Phase;
            if (_phaseKnown && phase != _phase && _sounds != null && phase == RunPhase.FloorCleared && _sounds.FloorCleared != null)
            {
                _source.PlayOneShot(_sounds.FloorCleared, _sounds.FloorClearedVolume);
                FloorClearedSounds++;
            }
            _phase = phase;
            _phaseKnown = true;
        }

        private void OnHeartsLost(int amount, string reason, bool endsRun)
        {
            if (_sounds == null)
                return;
            // The heart that ends the run plays the game-over sting instead: one sound, not two at once.
            if (endsRun)
            {
                if (_sounds.GameOver != null)
                {
                    _source.PlayOneShot(_sounds.GameOver, _sounds.GameOverVolume);
                    GameOverSounds++;
                }
                return;
            }
            if (_sounds.HeartLost == null)
                return;
            _source.PlayOneShot(_sounds.HeartLost, _sounds.HeartLostVolume);
            HeartSoundsPlayed++;
        }

        private void OnDestroy()
        {
            if (_subscribed != null)
                _subscribed.HeartsLost -= OnHeartsLost;
        }
    }
}
