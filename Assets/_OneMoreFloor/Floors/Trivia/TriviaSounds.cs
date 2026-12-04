using UnityEngine;

namespace OneMoreFloor.Floors.Trivia
{
    /// <summary>
    /// Trivia's sounds and their volumes (Data/Floors/TriviaSounds.asset), heard on every player's machine.
    /// A wrong answer has no sting of its own: it costs a heart, and the run's heart-lost sound plays (RunSounds).
    /// </summary>
    [CreateAssetMenu(menuName = "OneMoreFloor/Trivia Sounds", fileName = "TriviaSounds")]
    public sealed class TriviaSounds : ScriptableObject
    {
        [SerializeField, Tooltip("Plays when the team's answer is right.")]
        private AudioClip answerRight;

        [SerializeField, Range(0f, 1f)]
        private float answerRightVolume = 1f;

        [SerializeField, Tooltip("The audience applauds a right answer, with the sting.")]
        private AudioClip applause;

        [SerializeField, Range(0f, 1f)]
        private float applauseVolume = 0.55f;

        [SerializeField, Tooltip("Plays when a tied question is asked again.")]
        private AudioClip askAgain;

        [SerializeField, Range(0f, 1f)]
        private float askAgainVolume = 0.7f;

        [SerializeField, Tooltip("Plays for the player who presses an answer (a key or a click); only they hear it.")]
        private AudioClip buttonPress;

        [SerializeField, Range(0f, 1f)]
        private float buttonPressVolume = 0.8f;

        [SerializeField, Tooltip("Loops while the floor is on, until all questions are answered.")]
        private AudioClip music;

        [SerializeField, Range(0f, 1f)]
        private float musicVolume = 0.3f;

        public AudioClip AnswerRight => answerRight;
        public float AnswerRightVolume => answerRightVolume;
        public AudioClip Applause => applause;
        public float ApplauseVolume => applauseVolume;
        public AudioClip AskAgain => askAgain;
        public float AskAgainVolume => askAgainVolume;
        public AudioClip ButtonPress => buttonPress;
        public float ButtonPressVolume => buttonPressVolume;
        public AudioClip Music => music;
        public float MusicVolume => musicVolume;
    }
}
