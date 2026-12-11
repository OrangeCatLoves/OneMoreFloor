using UnityEngine;

namespace OneMoreFloor.Game.Characters
{
    /// <summary>
    /// Receives the events the starter animations send (footsteps and landings), so a character built by
    /// <see cref="CharacterBuilder"/> can play them without "no receiver" errors. Nothing listens yet; the player's
    /// footstep sounds come from its own controller.
    /// </summary>
    public sealed class AnimationEventSink : MonoBehaviour
    {
        public int Footsteps { get; private set; }

        private void OnFootstep(AnimationEvent animationEvent) => Footsteps++;

        private void OnLand(AnimationEvent animationEvent)
        {
        }
    }
}
