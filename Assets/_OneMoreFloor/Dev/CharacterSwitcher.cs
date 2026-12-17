using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using OneMoreFloor.FloorSDK;
using OneMoreFloor.Game.Characters;
using TMPro;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.InputSystem;
using UnityEngine.Playables;
using UnityEngine.UI;

namespace OneMoreFloor.Dev
{
    /// <summary>
    /// The character switcher (scene Assets/_OneMoreFloor/Dev/Scenes/CharacterSwitcher.unity): pick a body, skin
    /// tone, hair colour, hat, scarf, shirt, pants, pet and animation, see them on the character, and run the fit
    /// check on the current look or on every body in every outfit. The lineup shows all five bodies in the same gear.
    /// Mouse: right-drag turns the camera, the wheel zooms. Keys: R random look, C check fit, L lineup, T turntable,
    /// F1 hides the panels.
    /// </summary>
    public sealed class CharacterSwitcher : MonoBehaviour
    {
        private const string Table = "Dev";
        private static readonly string[] Animations = { "idle", "walk", "run", "jump", "stress", "tpose" };

        [SerializeField] private MannequinCatalog catalog;
        [Tooltip("Idle, walk, run, jump: the Starter Assets' Humanoid clips.")]
        [SerializeField] private AnimationClip[] clips = new AnimationClip[4];
        [SerializeField] private Camera viewCamera;

        private readonly List<CharacterBuilder> builders = new List<CharacterBuilder>();
        private readonly List<PlayableGraph> graphs = new List<PlayableGraph>();
        private readonly Dictionary<string, TextMeshProUGUI> values = new Dictionary<string, TextMeshProUGUI>();
        private readonly Dictionary<string, Image> swatches = new Dictionary<string, Image>();
        private CharacterLook look = new CharacterLook();
        private int anim;
        private bool lineup, turntable = true, busy;
        private float yaw = 200f, pitch = 6f, distance = 4.4f, spin;
        private TextMeshProUGUI report;
        private RectTransform left, right;
        private InputAction orbitHold, orbitDelta, zoom, randomKey, checkKey, lineupKey, turnKey, hideKey;
        private readonly System.Random random = new System.Random();
        private List<FitPose> stress;
        private HumanPoseHandler[] stressHandlers = Array.Empty<HumanPoseHandler>();

        public MannequinCatalog Catalog { get => catalog; set => catalog = value; }
        public IReadOnlyList<CharacterBuilder> Builders => builders;
        public CharacterLook Look => look;

        private void Start()
        {
            stress = FitPose.RangeOfMotion();
            look.body = catalog.bodies[0].name;
            BuildUi();
            orbitHold = Bind(InputActionType.Button, "<Mouse>/rightButton");
            orbitDelta = Bind(InputActionType.Value, "<Mouse>/delta");
            zoom = Bind(InputActionType.Value, "<Mouse>/scroll/y");
            randomKey = Bind(InputActionType.Button, "<Keyboard>/r");
            checkKey = Bind(InputActionType.Button, "<Keyboard>/c");
            lineupKey = Bind(InputActionType.Button, "<Keyboard>/l");
            turnKey = Bind(InputActionType.Button, "<Keyboard>/t");
            hideKey = Bind(InputActionType.Button, "<Keyboard>/f1");
            Rebuild();
        }

        private static InputAction Bind(InputActionType type, string binding)
        {
            var action = new InputAction(type: type, binding: binding);
            action.Enable();
            return action;
        }

        private void OnDestroy()
        {
            StopAnimation();
            foreach (var h in stressHandlers)
                h.Dispose();
            foreach (var a in new[] { orbitHold, orbitDelta, zoom, randomKey, checkKey, lineupKey, turnKey, hideKey })
                a?.Dispose();
        }

        // ------------------------------------------------------------------ the look

        /// <summary>Rebuild every shown character from the current look.</summary>
        public void Rebuild()
        {
            StopAnimation();
            int count = lineup ? catalog.bodies.Length : 1;
            while (builders.Count < count)
            {
                var go = new GameObject("Character");
                go.transform.SetParent(transform, false);
                var b = go.AddComponent<CharacterBuilder>();
                b.Catalog = catalog;
                builders.Add(b);
            }
            while (builders.Count > count)
            {
                Destroy(builders[builders.Count - 1].gameObject);
                builders.RemoveAt(builders.Count - 1);
            }
            for (int i = 0; i < count; i++)
            {
                var l = look.Clone();
                if (lineup)
                {
                    l.body = catalog.bodies[i].name;
                    if (look.skinTone < 0) l.skinTone = -1;
                    if (look.hairColour < 0) l.hairColour = -1;
                }
                builders[i].transform.localPosition = new Vector3((i - (count - 1) * 0.5f) * 0.85f, 0, 0);
                builders[i].Build(l);
            }
            StartAnimation();
            Refresh();
        }

        public void Step(string row, int delta)
        {
            switch (row)
            {
                case "body":
                    int b = (catalog.BodyIndex(look.body) + delta + catalog.bodies.Length) % catalog.bodies.Length;
                    look.body = catalog.bodies[b].name;
                    look.skinTone = look.hairColour = -1;
                    break;
                case "skin":
                    look.skinTone = Wrap(Current.SkinTone + delta, catalog.skinTones.Length);
                    break;
                case "hair":
                    look.hairColour = Wrap(Current.HairColour + delta, catalog.hairColours.Length);
                    break;
                case "anim":
                    anim = Wrap(anim + delta, Animations.Length);
                    StopAnimation();
                    StartAnimation();
                    Refresh();
                    return;
                default:
                    var slot = (GearSlot)Enum.Parse(typeof(GearSlot), row, true);
                    var options = new List<string> { "" };
                    options.AddRange(catalog.items.Where(i => i.slot == slot).Select(i => i.name));
                    look.Set(slot, options[Wrap(options.IndexOf(look.Get(slot)) + delta, options.Count)]);
                    break;
            }
            if (row == "skin" || row == "hair")
            {
                foreach (var builder in builders)
                    builder.SetColours(look.skinTone, look.hairColour);
                Refresh();
                return;
            }
            Rebuild();
        }

        public void Randomise()
        {
            look.body = catalog.bodies[random.Next(catalog.bodies.Length)].name;
            look.skinTone = random.Next(catalog.skinTones.Length);
            look.hairColour = random.Next(catalog.hairColours.Length);
            foreach (GearSlot slot in Enum.GetValues(typeof(GearSlot)))
            {
                var options = catalog.items.Where(i => i.slot == slot).Select(i => i.name).ToList();
                // Mostly dressed: an empty slot one time in four (and always, while the catalog has no items for it).
                look.Set(slot, options.Count == 0 || random.Next(4) == 0 ? "" : options[random.Next(options.Count)]);
            }
            Rebuild();
        }

        private CharacterBuilder Current => builders[0];

        private static int Wrap(int i, int n) => ((i % n) + n) % n;

        // ------------------------------------------------------------------ animation

        private void StartAnimation()
        {
            string id = Animations[anim];
            int clip = Array.IndexOf(Animations, id);
            if (clip < clips.Length && clips[clip] != null)
            {
                foreach (var b in builders)
                {
                    var graph = PlayableGraph.Create("Switcher");
                    var playable = AnimationClipPlayable.Create(graph, clips[clip]);
                    AnimationPlayableOutput.Create(graph, "Out", b.Animator).SetSourcePlayable(playable);
                    graph.Play();
                    graphs.Add(graph);
                }
            }
            else
            {
                stressHandlers = builders.Select(b => new HumanPoseHandler(b.Animator.avatar, b.Animator.transform)).ToArray();
            }
        }

        private void StopAnimation()
        {
            foreach (var g in graphs)
                if (g.IsValid())
                    g.Destroy();
            graphs.Clear();
            foreach (var h in stressHandlers)
                h.Dispose();
            stressHandlers = Array.Empty<HumanPoseHandler>();
        }

        private void LateUpdate()
        {
            if (busy)
                return;
            // Loop clips (the jump isn't a looping clip).
            for (int i = 0; i < graphs.Count; i++)
            {
                var p = (AnimationClipPlayable)graphs[i].GetOutput(0).GetSourcePlayable();
                if (p.GetTime() > p.GetAnimationClip().length)
                    p.SetTime(0);
            }
            if (stressHandlers.Length > 0)
            {
                string id = Animations[anim];
                var pose = id == "tpose" ? stress[0] : stress[1 + (int)(Time.time / 1.4f) % (stress.Count - 1)];
                for (int i = 0; i < builders.Count; i++)
                {
                    var human = new HumanPose { muscles = new float[HumanTrait.MuscleCount] };
                    stressHandlers[i].GetHumanPose(ref human);
                    Array.Clear(human.muscles, 0, human.muscles.Length);
                    for (int m = 0; m < HumanTrait.MuscleCount; m++)
                        if (pose.Muscles.TryGetValue(HumanTrait.MuscleName[m], out float v))
                            human.muscles[m] = v;
                    stressHandlers[i].SetHumanPose(ref human);
                }
            }
            UpdateCamera();
        }

        // ------------------------------------------------------------------ fit check

        private List<FitPose> CheckPoses()
        {
            var poses = FitPose.RangeOfMotion();
            int[] samples = { 2, 4, 4, 3 };
            for (int c = 0; c < clips.Length && c < samples.Length; c++)
                if (clips[c] != null)
                    foreach (var p in FitPose.Sampled(clips[c], samples[c]))
                    {
                        p.Name = Animations[c];
                        poses.Add(p);
                    }
            return poses;
        }

        public void CheckFit()
        {
            if (busy)
                return;
            StopAnimation();
            var sb = new StringBuilder();
            var poses = CheckPoses();
            foreach (var b in builders)
            {
                var r = FitChecker.Check(b, poses);
                sb.AppendLine($"<b>{BodyName(b.Look.body)}</b>");
                Describe(r, sb);
            }
            report.text = sb.ToString();
            StartAnimation();
        }

        public void CheckEverything() => StartCoroutine(CheckEverythingRoutine());

        /// <summary>Every body in every shirt × pants × scarf combination (27 each), with the hats and pets taking
        /// turns, checked in every pose. Runs a body per few frames so the screen keeps updating.</summary>
        private IEnumerator CheckEverythingRoutine()
        {
            if (busy)
                yield break;
            busy = true;
            bool wasLineup = lineup;
            var saved = look.Clone();
            lineup = false;
            var poses = CheckPoses();
            string[] Items(GearSlot s) => catalog.items.Where(i => i.slot == s).Select(i => i.name).ToArray();
            var shirts = Items(GearSlot.Shirt);
            var pants = Items(GearSlot.Pants);
            var scarves = Items(GearSlot.Scarf);
            var hats = Items(GearSlot.Hat);
            var pets = Items(GearSlot.Pet);
            var worst = new Dictionary<(string body, string item, FitIssueKind kind), FitIssue>();
            int done = 0, total = catalog.bodies.Length * shirts.Length * pants.Length * scarves.Length;
            foreach (var body in catalog.bodies)
            {
                int n = 0;
                foreach (var shirt in shirts)
                    foreach (var pant in pants)
                        foreach (var scarf in scarves)
                        {
                            look = new CharacterLook
                            {
                                body = body.name, shirt = shirt, pants = pant, scarf = scarf,
                                hat = hats[n % hats.Length], pet = pets[n % pets.Length],
                            };
                            n++;
                            StopAnimation();
                            while (builders.Count > 1)
                            {
                                Destroy(builders[builders.Count - 1].gameObject);
                                builders.RemoveAt(builders.Count - 1);
                            }
                            if (builders.Count == 0)
                            {
                                var go = new GameObject("Character");
                                go.transform.SetParent(transform, false);
                                builders.Add(go.AddComponent<CharacterBuilder>());
                                builders[0].Catalog = catalog;
                            }
                            builders[0].transform.localPosition = Vector3.zero;
                            builders[0].Build(look);
                            foreach (var issue in FitChecker.Check(builders[0], poses).Issues)
                            {
                                var key = (body.name, issue.Item, issue.Kind);
                                if (!worst.TryGetValue(key, out var w) || issue.Amount > w.Amount)
                                    worst[key] = issue;
                            }
                            done++;
                            report.text = UiText.Get(Table, "char_checking", done, total);
                            yield return null;
                        }
            }
            var sb = new StringBuilder();
            sb.AppendLine(UiText.Get(Table, "char_checked_all", total, poses.Count));
            if (worst.Count == 0)
                sb.AppendLine(UiText.Get(Table, "char_fit_clean"));
            foreach (var group in worst.GroupBy(kv => kv.Key.body))
            {
                sb.AppendLine($"<b>{BodyName(group.Key)}</b>");
                foreach (var issue in group.Select(kv => kv.Value).OrderBy(i => i.Item))
                    sb.AppendLine("  " + IssueText(issue));
            }
            Debug.Log("Character fit check, every combination:\n" + string.Join("\n", worst.Select(kv => $"{kv.Key.body}: {kv.Value}")));
            string text = sb.ToString();
            look = saved;
            lineup = wasLineup;
            busy = false;
            Rebuild();
            report.text = text;
        }

        private void Describe(FitReport r, StringBuilder sb)
        {
            var worst = r.Worst().ToList();
            if (worst.Count == 0)
                sb.AppendLine("  " + UiText.Get(Table, "char_fit_clean"));
            foreach (var issue in worst)
                sb.AppendLine("  " + IssueText(issue));
            sb.AppendLine(UiText.Get(Table, "char_poses_checked", r.PosesChecked));
        }

        private static string IssueText(FitIssue issue)
        {
            string kind = UiText.Get(Table, "char_kind_" + issue.Kind.ToString().ToLowerInvariant());
            string amount = issue.Kind == FitIssueKind.Stretch
                ? UiText.Get(Table, "char_ratio", issue.Amount.ToString("0.00"))
                : UiText.Get(Table, "char_mm", issue.Amount.ToString("0.0"));
            string item = string.Join(" / ", issue.Item.Split('/').Select(ItemName));
            return UiText.Get(Table, "char_issue", item, kind, amount, PoseName(issue.Pose));
        }

        private static string PoseName(FitPose pose) => pose.Clip != null
            ? UiText.Get(Table, "char_pose_clip", UiText.Get(Table, "char_anim_" + pose.Name), pose.Sample, pose.Samples)
            : UiText.Get(Table, "char_pose_" + pose.Name);

        private static string BodyName(string body) => UiText.Get(Table, "char_body_" + body);

        private static string ItemName(string item) =>
            string.IsNullOrEmpty(item) ? UiText.Get(Table, "char_none") : UiText.Get(Table, "char_item_" + item);

        // ------------------------------------------------------------------ UI and camera

        private static readonly string[] Rows = { "body", "skin", "hair", "hat", "scarf", "shirt", "pants", "pet", "anim" };

        private void BuildUi()
        {
            var canvas = UiKit.CreateCanvas("SwitcherCanvas", 10);
            canvas.transform.SetParent(transform, false);
            var panel = new Color(0.02f, 0.06f, 0.1f, 0.82f);
            var button = new Color(0.25f, 0.3f, 0.4f);
            left = UiKit.Panel(canvas.transform, "Look", new Vector2(0.005f, 0.06f), new Vector2(0.25f, 0.985f), panel);
            right = UiKit.Panel(canvas.transform, "Fit", new Vector2(0.73f, 0.06f), new Vector2(0.995f, 0.985f), panel);
            UiKit.Label(left, "Title", 30, TextAlignmentOptions.Center, new Color(0.55f, 0.9f, 1f),
                new Vector2(0, 0.93f), new Vector2(1, 1), FontStyles.Bold).text = UiText.Get(Table, "char_title");
            float rowH = 0.058f;
            for (int i = 0; i < Rows.Length; i++)
            {
                string row = Rows[i];
                float top = 0.92f - i * rowH, bottom = top - rowH + 0.006f;
                UiKit.Label(left, row + "Name", 20, TextAlignmentOptions.Left, UiKit.Ink, new Vector2(0, bottom),
                    new Vector2(0.34f, top)).text = UiText.Get(Table, "char_row_" + row);
                UiKit.Button(left, row + "Prev", button, new Vector2(0.34f, bottom), new Vector2(0.44f, top),
                    () => Step(row, -1), out var prev, 26);
                prev.text = "<";
                var value = UiKit.Label(left, row + "Value", 20, TextAlignmentOptions.Center, UiKit.Gold,
                    new Vector2(0.44f, bottom), new Vector2(0.88f, top), FontStyles.Bold);
                values[row] = value;
                UiKit.Button(left, row + "Next", button, new Vector2(0.88f, bottom), new Vector2(0.98f, top),
                    () => Step(row, +1), out var next, 26);
                next.text = ">";
                if (row == "skin" || row == "hair")
                {
                    var sw = UiKit.Panel(left, row + "Swatch", new Vector2(0.46f, bottom + 0.012f), new Vector2(0.52f, top - 0.012f), Color.white);
                    swatches[row] = sw.GetComponent<Image>();
                }
            }
            string[] actions = { "char_random", "char_check", "char_check_all", "char_lineup", "char_turntable" };
            Action[] calls = { Randomise, CheckFit, CheckEverything, ToggleLineup, () => { turntable = !turntable; Refresh(); } };
            for (int i = 0; i < actions.Length; i++)
            {
                float top = 0.92f - Rows.Length * rowH - 0.02f - i * 0.062f;
                var b = UiKit.Button(left, actions[i], button, new Vector2(0.04f, top - 0.055f), new Vector2(0.96f, top), calls[i], out var label, 22);
                label.text = UiText.Get(Table, actions[i]);
                b.name = actions[i];
            }
            UiKit.Label(left, "Hint", 15, TextAlignmentOptions.Center, UiKit.Ink, new Vector2(0, 0), new Vector2(1, 0.05f),
                FontStyles.Italic).text = UiText.Get(Table, "char_hint");
            UiKit.Label(right, "FitTitle", 26, TextAlignmentOptions.Center, new Color(0.55f, 0.9f, 1f),
                new Vector2(0, 0.94f), new Vector2(1, 1), FontStyles.Bold).text = UiText.Get(Table, "char_fit_title");
            report = UiKit.Label(right, "Report", 18, TextAlignmentOptions.TopLeft, UiKit.Ink, new Vector2(0, 0.02f), new Vector2(1, 0.93f));
            report.enableAutoSizing = true;
            report.fontSizeMin = 10;
            report.text = UiText.Get(Table, "char_fit_hint");
        }

        public void ToggleLineup()
        {
            lineup = !lineup;
            distance = lineup ? 7.5f : 4.4f;
            Rebuild();
        }

        private void Refresh()
        {
            if (values.Count == 0 || builders.Count == 0)
                return;
            values["body"].text = lineup ? UiText.Get(Table, "char_all_bodies") : BodyName(look.body);
            values["skin"].text = $"{Current.SkinTone + 1}/{catalog.skinTones.Length}";
            values["hair"].text = $"{Current.HairColour + 1}/{catalog.hairColours.Length}";
            swatches["skin"].color = catalog.skinTones[Current.SkinTone];
            swatches["hair"].color = catalog.hairColours[Current.HairColour];
            foreach (GearSlot slot in Enum.GetValues(typeof(GearSlot)))
                values[slot.ToString().ToLowerInvariant()].text = ItemName(look.Get(slot));
            values["anim"].text = UiText.Get(Table, "char_anim_" + Animations[anim]);
        }

        private void Update()
        {
            if (randomKey.WasPressedThisFrame()) Randomise();
            if (checkKey.WasPressedThisFrame()) CheckFit();
            if (lineupKey.WasPressedThisFrame()) ToggleLineup();
            if (turnKey.WasPressedThisFrame()) { turntable = !turntable; Refresh(); }
            if (hideKey.WasPressedThisFrame())
            {
                left.gameObject.SetActive(!left.gameObject.activeSelf);
                right.gameObject.SetActive(left.gameObject.activeSelf);
            }
            if (orbitHold.IsPressed())
            {
                var d = orbitDelta.ReadValue<Vector2>();
                yaw += d.x * 0.25f;
                pitch = Mathf.Clamp(pitch - d.y * 0.2f, -20f, 60f);
            }
            float z = zoom.ReadValue<float>();
            if (Mathf.Abs(z) > 0.01f)
                distance = Mathf.Clamp(distance * (z > 0 ? 0.9f : 1.1f), 0.6f, 12f);
        }

        private void UpdateCamera()
        {
            if (viewCamera == null)
                return;
            if (turntable && !orbitHold.IsPressed())
                spin += Time.deltaTime * 20f;
            var target = transform.position + Vector3.up * (distance < 1.8f ? 1.55f : 0.95f);
            var rot = Quaternion.Euler(pitch, yaw + spin, 0);
            viewCamera.transform.position = target - rot * Vector3.forward * distance;
            viewCamera.transform.rotation = rot;
        }
    }
}
