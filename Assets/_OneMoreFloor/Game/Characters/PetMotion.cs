using UnityEngine;

namespace OneMoreFloor.Game.Characters
{
    /// <summary>
    /// Small idle motion for a pet, so it reads as alive: the cat breathes, looks around and swishes its tail; the
    /// robot bobs, wobbles its antenna, blinks and its thruster pulses. Purely visual; numbers are fixed here as they
    /// only shape a look (not gameplay).
    /// </summary>
    public sealed class PetMotion : MonoBehaviour
    {
        private string kind;
        private Transform spine, head, antenna, eyes, thruster, root;
        private readonly Transform[] tail = new Transform[4];
        private Quaternion spineRest, headRest, antennaRest;
        private readonly Quaternion[] tailRest = new Quaternion[4];
        private Vector3 rootRest, eyesScale;
        private float seed;

        public void Setup(string petKind)
        {
            kind = petKind;
            root = CharacterBuilder.FindDeep(transform, "Root");
            spine = CharacterBuilder.FindDeep(transform, "Spine");
            head = CharacterBuilder.FindDeep(transform, "Head");
            antenna = CharacterBuilder.FindDeep(transform, "Antenna");
            eyes = CharacterBuilder.FindDeep(transform, "Eyes");
            thruster = CharacterBuilder.FindDeep(transform, "Thruster");
            for (int i = 0; i < 4; i++)
                tail[i] = CharacterBuilder.FindDeep(transform, "Tail" + (i + 1));
            if (spine) spineRest = spine.localRotation;
            if (head) headRest = head.localRotation;
            if (antenna) antennaRest = antenna.localRotation;
            for (int i = 0; i < 4; i++)
                if (tail[i]) tailRest[i] = tail[i].localRotation;
            if (root) rootRest = root.localPosition;
            if (eyes) eyesScale = eyes.localScale;
            seed = Mathf.Abs(GetInstanceID() % 100) * 0.37f;
        }

        private void LateUpdate()
        {
            float t = Time.time + seed;
            if (kind == "Cat")
            {
                if (spine) spine.localRotation = spineRest * Quaternion.Euler(Mathf.Sin(t * 1.6f) * 1.5f, 0, 0);
                if (head)
                {
                    float look = Mathf.PerlinNoise(t * 0.25f, 0.3f) * 2 - 1;
                    float tilt = Mathf.PerlinNoise(0.7f, t * 0.2f) * 2 - 1;
                    head.localRotation = headRest * Quaternion.Euler(tilt * 8f, look * 28f, tilt * 6f);
                }
                for (int i = 0; i < 4; i++)
                    if (tail[i])
                        tail[i].localRotation = tailRest[i] *
                            Quaternion.Euler(0, 0, Mathf.Sin(t * 1.8f - i * 0.6f) * (6f + 5f * i));
            }
            else
            {
                if (root) root.localPosition = rootRest + Vector3.up * (Mathf.Sin(t * 2.1f) * 0.012f);
                if (root) root.localRotation = Quaternion.Euler(Mathf.Sin(t * 1.3f) * 4f, Mathf.Sin(t * 0.6f) * 12f, Mathf.Sin(t * 1.7f) * 3f);
                if (antenna) antenna.localRotation = antennaRest * Quaternion.Euler(Mathf.Sin(t * 5f) * 7f, 0, Mathf.Cos(t * 4.3f) * 7f);
                if (eyes)
                {
                    float blink = Mathf.Repeat(t, 3.7f) < 0.12f ? 0.1f : 1f;
                    eyes.localScale = new Vector3(eyesScale.x, eyesScale.y * blink, eyesScale.z);
                }
                if (thruster) thruster.localScale = Vector3.one * (1f + Mathf.Sin(t * 12f) * 0.06f);
            }
        }
    }
}
