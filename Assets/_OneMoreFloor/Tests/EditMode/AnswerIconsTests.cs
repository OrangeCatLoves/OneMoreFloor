using System.Linq;
using NUnit.Framework;
using OneMoreFloor.FloorSDK;
using UnityEngine;

namespace OneMoreFloor.Tests.EditMode
{
    // Owner, 4 Dec 2026: the answers are marked with a star, a note, a gem and a crown, drawn in code.
    public class AnswerIconsTests
    {
        [Test]
        public void EachAnswerHasAFilledSymbol_WithSmoothEdges()
        {
            for (int answer = 0; answer < AnswerIcons.Count; answer++)
            {
                Color32[] pixels = AnswerIcons.Get(answer).texture.GetPixels32();
                float filled = pixels.Count(p => p.a == 255) / (float)pixels.Length;
                int edge = pixels.Count(p => p.a > 0 && p.a < 255);

                Assert.That(filled, Is.InRange(0.15f, 0.75f), $"Answer {answer + 1}'s symbol should fill part of its square.");
                Assert.That(edge, Is.GreaterThan(0), $"Answer {answer + 1}'s symbol should have smoothed (part-covered) edge pixels.");
            }
        }

        [Test]
        public void TheFourSymbolsLookDifferent()
        {
            for (int a = 0; a < AnswerIcons.Count; a++)
                for (int b = a + 1; b < AnswerIcons.Count; b++)
                {
                    Color32[] first = AnswerIcons.Get(a).texture.GetPixels32(), second = AnswerIcons.Get(b).texture.GetPixels32();
                    float differ = first.Zip(second, (p, q) => Mathf.Abs(p.a - q.a) > 128 ? 1 : 0).Sum() / (float)first.Length;
                    Assert.That(differ, Is.GreaterThan(0.08f), $"Answers {a + 1} and {b + 1} should have clearly different symbols.");
                }
        }

        [Test]
        public void ThereIsAColourForEverySymbol()
        {
            Assert.That(UiKit.AnswerColours.Length, Is.EqualTo(AnswerIcons.Count));
        }
    }
}
