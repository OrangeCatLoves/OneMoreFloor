using UnityEngine;

namespace OneMoreFloor.Game
{
    /// <summary>
    /// Plays the run's sounds on each player's machine (RunManager adds it): the heart-lost sound whenever the
    /// team loses hearts. The sound isn't placed in the room: everyone hears the team's loss the same way.
    /// </summary>
    public sealed class RunAudio : MonoBehaviour
    {
        private RunSounds _sounds;
        private AudioSource _source;
        private RunManager _subscribed;

        /// <summary>How many heart-lost sounds this machine has started (tests read it).</summary>
        public int HeartSoundsPlayed { get; private set; }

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
            if (run == _subscribed)
                return;
            if (_subscribed != null)
                _subscribed.HeartsLost -= OnHeartsLost;
            if (run != null)
                run.HeartsLost += OnHeartsLost;
            _subscribed = run;
        }

        private void OnHeartsLost(int amount, string reason)
        {
            if (_sounds == null || _sounds.HeartLost == null)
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
