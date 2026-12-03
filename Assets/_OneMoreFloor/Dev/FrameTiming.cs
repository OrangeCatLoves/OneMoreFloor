using System;
using System.Linq;
using UnityEngine;

namespace OneMoreFloor.Dev
{
    /// <summary>
    /// Records how long each of the last 600 frames took, in the Editor while playing, so stutter can be measured
    /// instead of guessed: OneMoreFloor.Dev.FrameTiming.Report() (e.g. through tools/homepc/unity-eval.sh).
    /// Uneven frame times look like jitter even when every movement is computed correctly.
    /// </summary>
    public sealed class FrameTiming : MonoBehaviour
    {
        private const int Capacity = 600;
        private static readonly float[] Samples = new float[Capacity];
        private static int _count;
        private static int _next;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Create()
        {
            _count = 0;
            _next = 0;
            if (!Application.isEditor || FindAnyObjectByType<FrameTiming>() != null)
                return;
            var go = new GameObject("FrameTiming");
            DontDestroyOnLoad(go);
            go.AddComponent<FrameTiming>();
        }

        private void Update()
        {
            Samples[_next] = Time.unscaledDeltaTime;
            _next = (_next + 1) % Capacity;
            _count = Math.Min(_count + 1, Capacity);
        }

        /// <summary>Frame-time statistics over the recorded frames (the first frames after a load are noisy).</summary>
        public static string Report()
        {
            if (_count < 30)
                return "not enough frames recorded yet";
            float[] ms = Samples.Take(_count).Select(s => s * 1000f).OrderBy(v => v).ToArray();
            float mean = ms.Average();
            float spread = Mathf.Sqrt(ms.Select(v => (v - mean) * (v - mean)).Average());
            int uneven = ms.Count(v => Mathf.Abs(v - mean) > 2f);
            return $"{_count} frames: {1000f / mean:F1} fps, mean {mean:F2} ms, spread {spread:F2} ms, " +
                   $"min {ms[0]:F2} / median {ms[ms.Length / 2]:F2} / max {ms[ms.Length - 1]:F2} ms, " +
                   $"{100f * uneven / ms.Length:F1}% of frames more than 2 ms off; target {Application.targetFrameRate}, " +
                   $"vSync {QualitySettings.vSyncCount}, screen {Screen.currentResolution.refreshRateRatio.value:F1} Hz";
        }
    }
}
