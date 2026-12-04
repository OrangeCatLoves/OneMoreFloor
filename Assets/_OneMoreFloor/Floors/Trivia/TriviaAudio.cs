using UnityEngine;

namespace OneMoreFloor.Floors.Trivia
{
    /// <summary>
    /// Trivia's sounds on each player's machine (the presenter adds it): the music loop while the floor is on, a sting
    /// and applause for a right answer, a sting when a tie is asked again, and the player's own button presses.
    /// The sounds aren't placed in the room: everyone hears the show the same way.
    /// </summary>
    public sealed class TriviaAudio : MonoBehaviour
    {
        private TriviaFloor _floor;
        private AudioSource _effects;
        private AudioSource _music;
        private bool _wasRevealing;

        /// <summary>How many of each sound this machine has started (tests read these).</summary>
        public int RightAnswerSounds { get; private set; }
        public int ApplauseSounds { get; private set; }
        public int AskAgainSounds { get; private set; }
        public int ButtonPresses { get; private set; }

        public bool MusicPlaying => _music != null && _music.isPlaying;

        private TriviaSounds Sounds => _floor != null && _floor.Settings != null ? _floor.Settings.Sounds : null;

        public void Use(TriviaFloor floor) => _floor = floor;

        /// <summary>The local player pressed an answer.</summary>
        public void ButtonPressed()
        {
            TriviaSounds sounds = Sounds;
            if (sounds != null && Play(sounds.ButtonPress, sounds.ButtonPressVolume))
                ButtonPresses++;
        }

        private void Awake()
        {
            _effects = gameObject.AddComponent<AudioSource>();
            _effects.playOnAwake = false;
            _effects.spatialBlend = 0f;
            _music = gameObject.AddComponent<AudioSource>();
            _music.playOnAwake = false;
            _music.spatialBlend = 0f;
            _music.loop = true;
        }

        private void Update()
        {
            TriviaSounds sounds = Sounds;
            if (sounds == null)
                return;

            // Music from the moment the floor is on until every question is answered.
            bool showOn = _floor.IsActive && _floor.Stage != TriviaStage.Finished;
            if (showOn && !_music.isPlaying && sounds.Music != null)
            {
                _music.clip = sounds.Music;
                _music.volume = sounds.MusicVolume;
                _music.Play();
            }
            else if (!showOn && _music.isPlaying)
            {
                _music.Stop();
            }

            // One sting as each reveal begins: the votes and the outcome arrive together.
            bool revealing = _floor.Stage == TriviaStage.Reveal;
            if (revealing && !_wasRevealing)
                Reveal(sounds, _floor.Outcome);
            _wasRevealing = revealing;
        }

        private void Reveal(TriviaSounds sounds, VoteOutcome outcome)
        {
            if (outcome == VoteOutcome.Correct)
            {
                if (Play(sounds.AnswerRight, sounds.AnswerRightVolume))
                    RightAnswerSounds++;
                if (Play(sounds.Applause, sounds.ApplauseVolume))
                    ApplauseSounds++;
            }
            else if (outcome == VoteOutcome.TieAskAgain)
            {
                if (Play(sounds.AskAgain, sounds.AskAgainVolume))
                    AskAgainSounds++;
            }
        }

        private bool Play(AudioClip clip, float volume)
        {
            if (clip == null)
                return false;
            _effects.PlayOneShot(clip, volume);
            return true;
        }
    }
}
