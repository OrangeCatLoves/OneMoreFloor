using UnityEngine;

namespace OneMoreFloor.FloorSDK
{
    /// <summary>
    /// The four answer symbols (owner, 4 Dec 2026: star, note, gem and crown, as on the podium buttons), drawn in
    /// code the first time they are needed, because the game's font has no star or crown. White on clear, so an
    /// Image's colour tints them. The shapes match SYMBOLS in tools/blender/build_trivia.py: change both together.
    /// </summary>
    public static class AnswerIcons
    {
        public const int Count = 4;
        private const int Pixels = 128;

        // The drawing area runs a little past the shapes (-1..1), so edges stay smooth in the smaller mipmaps.
        private const float Margin = 1.04f;

        private static readonly string[] Names = { "Star", "Note", "Gem", "Crown" };
        private static Sprite[] _icons;

        /// <summary>Answer 0-3's symbol: star, note, gem, crown.</summary>
        public static Sprite Get(int answer)
        {
            if (_icons == null)
            {
                _icons = new Sprite[Count];
                for (int i = 0; i < Count; i++)
                    _icons[i] = Draw(Outlines(i), Names[i]);
            }
            return _icons[answer];
        }

        // Each symbol as filled outlines in a -1..1 square, y up; it is everything inside any of its outlines.
        private static Vector2[][] Outlines(int answer)
        {
            switch (answer)
            {
                case 0:
                    var star = new Vector2[10];
                    for (int i = 0; i < star.Length; i++)
                    {
                        float radius = i % 2 == 0 ? 0.92f : 0.37f, angle = Mathf.PI / 2f + i * Mathf.PI / 5f;
                        star[i] = new Vector2(radius * Mathf.Cos(angle), radius * Mathf.Sin(angle));
                    }
                    return new[] { star };
                case 1:
                    return new[]
                    {
                        Ellipse(new Vector2(-0.26f, -0.5f), 0.44f, 0.32f, 20f * Mathf.Deg2Rad),
                        new[] { new Vector2(0.03f, -0.5f), new Vector2(0.17f, -0.5f), new Vector2(0.17f, 0.86f), new Vector2(0.03f, 0.86f) },
                        new[] { new Vector2(0.10f, 0.86f), new Vector2(0.10f, 0.58f), new Vector2(0.70f, 0.12f), new Vector2(0.70f, 0.40f) },
                    };
                case 2:
                    return new[] { new[] { new Vector2(0f, 0.95f), new Vector2(-0.72f, 0f), new Vector2(0f, -0.95f), new Vector2(0.72f, 0f) } };
                default:
                    return new[]
                    {
                        new[]
                        {
                            new Vector2(-0.82f, -0.6f), new Vector2(0.82f, -0.6f), new Vector2(0.92f, 0.52f), new Vector2(0.47f, 0.06f),
                            new Vector2(0f, 0.76f), new Vector2(-0.47f, 0.06f), new Vector2(-0.92f, 0.52f),
                        },
                    };
            }
        }

        private static Vector2[] Ellipse(Vector2 centre, float across, float up, float turn, int points = 28)
        {
            var outline = new Vector2[points];
            float c = Mathf.Cos(turn), s = Mathf.Sin(turn);
            for (int i = 0; i < points; i++)
            {
                float t = i * 2f * Mathf.PI / points;
                float x = across * Mathf.Cos(t), y = up * Mathf.Sin(t);
                outline[i] = centre + new Vector2(x * c - y * s, x * s + y * c);
            }
            return outline;
        }

        // Smooth edges: each pixel is as opaque as the distance from its centre to the edge says it is covered.
        private static Sprite Draw(Vector2[][] outlines, string name)
        {
            var texture = new Texture2D(Pixels, Pixels, TextureFormat.RGBA32, true)
            {
                name = "AnswerIcon_" + name,
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Trilinear,
            };
            var colours = new Color32[Pixels * Pixels];
            float unitsPerPixel = 2f * Margin / Pixels;
            for (int y = 0; y < Pixels; y++)
            {
                for (int x = 0; x < Pixels; x++)
                {
                    var point = new Vector2((x + 0.5f) * unitsPerPixel - Margin, (y + 0.5f) * unitsPerPixel - Margin);
                    float inside = float.MinValue;   // distance to the nearest edge: positive inside the symbol
                    foreach (Vector2[] outline in outlines)
                        inside = Mathf.Max(inside, SignedDistance(outline, point));
                    colours[y * Pixels + x] = new Color32(255, 255, 255, (byte)Mathf.RoundToInt(255f * Mathf.Clamp01(0.5f + inside / unitsPerPixel)));
                }
            }
            texture.SetPixels32(colours);
            texture.Apply(true);
            var sprite = Sprite.Create(texture, new Rect(0f, 0f, Pixels, Pixels), new Vector2(0.5f, 0.5f), Pixels);
            sprite.name = texture.name;
            return sprite;
        }

        private static float SignedDistance(Vector2[] outline, Vector2 point)
        {
            bool inside = false;
            float nearest = float.MaxValue;
            for (int i = 0, j = outline.Length - 1; i < outline.Length; j = i++)
            {
                Vector2 a = outline[j], b = outline[i];
                if ((b.y > point.y) != (a.y > point.y) && point.x < (a.x - b.x) * (point.y - b.y) / (a.y - b.y) + b.x)
                    inside = !inside;
                Vector2 edge = b - a;
                float along = Mathf.Clamp01(Vector2.Dot(point - a, edge) / edge.sqrMagnitude);
                nearest = Mathf.Min(nearest, (point - (a + along * edge)).magnitude);
            }
            return inside ? nearest : -nearest;
        }
    }
}
