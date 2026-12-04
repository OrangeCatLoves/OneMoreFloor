using UnityEngine;

namespace OneMoreFloor.Game
{
    /// <summary>
    /// The run's sound effects and their volumes (Data/RunSounds.asset). Every player hears them.
    /// Owner, 4 Dec 2026: a lost heart is marked by a sound, not by "-1" on screen.
    /// </summary>
    [CreateAssetMenu(fileName = "RunSounds", menuName = "OneMoreFloor/Run Sounds")]
    public sealed class RunSounds : ScriptableObject
    {
        [SerializeField, Tooltip("Plays when the team loses hearts, for any reason.")]
        private AudioClip heartLost;

        [SerializeField, Range(0f, 1f)]
        private float heartLostVolume = 1f;

        [SerializeField, Tooltip("The audience cheers when the team clears a floor.")]
        private AudioClip floorCleared;

        [SerializeField, Range(0f, 1f)]
        private float floorClearedVolume = 0.8f;

        [SerializeField, Tooltip("Plays when the team runs out of hearts.")]
        private AudioClip gameOver;

        [SerializeField, Range(0f, 1f)]
        private float gameOverVolume = 1f;

        public AudioClip HeartLost => heartLost;
        public float HeartLostVolume => heartLostVolume;
        public AudioClip FloorCleared => floorCleared;
        public float FloorClearedVolume => floorClearedVolume;
        public AudioClip GameOver => gameOver;
        public float GameOverVolume => gameOverVolume;
    }
}
