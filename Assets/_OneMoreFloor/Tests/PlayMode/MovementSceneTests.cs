using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using FishNet;
using NUnit.Framework;
using OneMoreFloor.Game;
using Unity.Cinemachine;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using Object = UnityEngine.Object;

namespace OneMoreFloor.Tests.PlayMode
{
    /// <summary>Runs the real scene as a local host, driven by simulated keyboard and mouse input.</summary>
    public class MovementSceneTests
    {
        private const string SceneName = "MovementTest";
        private const float SpawnTimeoutSeconds = 15f;

        private Keyboard _keyboard;
        private Mouse _mouse;
        private InputSettings.BackgroundBehavior _backgroundBehavior;
        private InputSettings.EditorInputBehaviorInPlayMode _editorBehavior;
        private PlayerController _player;
        private readonly System.Collections.Generic.List<InputDevice> _disabledDevices = new System.Collections.Generic.List<InputDevice>();

        [UnitySetUp]
        public IEnumerator SetUp()
        {
            // Lets simulated input reach the game with no focused window.
            _backgroundBehavior = InputSystem.settings.backgroundBehavior;
            _editorBehavior = InputSystem.settings.editorInputBehaviorInPlayMode;
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;

            _keyboard = InputSystem.AddDevice<Keyboard>();
            _mouse = InputSystem.AddDevice<Mouse>();

            // Real mouse and keyboard input (someone at the machine, or a remote-desktop app such as
            // Parsec) would steer the player mid-test. Only the simulated devices count while a test runs.
            foreach (InputDevice device in InputSystem.devices.ToArray())
            {
                if (device == _keyboard || device == _mouse || !device.enabled || !(device is Pointer || device is Keyboard))
                    continue;
                InputSystem.DisableDevice(device);
                _disabledDevices.Add(device);
            }

            yield return SceneManager.LoadSceneAsync(SceneName, LoadSceneMode.Single);

            float deadline = Time.realtimeSinceStartup + SpawnTimeoutSeconds;
            while (FindLocalPlayer() == null && Time.realtimeSinceStartup < deadline)
                yield return null;

            _player = FindLocalPlayer();
            Assert.That(_player, Is.Not.Null, "The host should have spawned a local player.");

            // Lets the character settle on the ground.
            yield return new WaitForSeconds(0.5f);
        }

        [UnityTearDown]
        public IEnumerator TearDown()
        {
            InputSystem.RemoveDevice(_keyboard);
            InputSystem.RemoveDevice(_mouse);
            foreach (InputDevice device in _disabledDevices)
                InputSystem.EnableDevice(device);
            _disabledDevices.Clear();
            InputSystem.settings.backgroundBehavior = _backgroundBehavior;
            InputSystem.settings.editorInputBehaviorInPlayMode = _editorBehavior;

            if (InstanceFinder.NetworkManager != null)
            {
                GameObject network = InstanceFinder.NetworkManager.gameObject;
                InstanceFinder.ClientManager.StopConnection();
                InstanceFinder.ServerManager.StopConnection(true);
                Object.Destroy(network);
            }

            // Other tests must not find this scene's ground and walls still loaded.
            Scene empty = SceneManager.CreateScene("TestEmptyScene" + Guid.NewGuid());
            SceneManager.SetActiveScene(empty);
            yield return SceneManager.UnloadSceneAsync(SceneName);
        }

        private static PlayerController FindLocalPlayer()
        {
            return Object.FindObjectsByType<PlayerController>(FindObjectsSortMode.None).FirstOrDefault(player => player.IsLocalPlayer);
        }

        private void Hold(params Key[] keys)
        {
            InputSystem.QueueStateEvent(_keyboard, new KeyboardState(keys));
        }

        private IEnumerator Tap(Key key)
        {
            Hold(key);
            yield return null;
            yield return null;
            Hold();
            yield return null;
        }

        private IEnumerator ScrollIn(float notches)
        {
            InputSystem.QueueStateEvent(_mouse, new MouseState { scroll = new Vector2(0f, notches) });
            yield return null;
            InputSystem.QueueStateEvent(_mouse, new MouseState());
            yield return null;
        }

        [Test]
        public void TheHost_RunsAsServerAndClient()
        {
            Assert.That(InstanceFinder.NetworkManager.IsServerStarted, Is.True);
            Assert.That(InstanceFinder.NetworkManager.IsClientStarted, Is.True);
            Assert.That(Object.FindObjectsByType<PlayerController>(FindObjectsSortMode.None).Length, Is.EqualTo(1));
        }

        [Test]
        public void TheCamera_FollowsTheLocalPlayerInThirdPerson()
        {
            var virtualCamera = Object.FindAnyObjectByType<CinemachineCamera>();

            Assert.That(virtualCamera.Follow, Is.EqualTo(_player.CameraTarget));
            Assert.That(_player.Zoom.IsFirstPerson, Is.False);
            Assert.That(_player.IsBodyVisible, Is.True);
        }

        [UnityTest]
        public IEnumerator HoldingW_MovesThePlayer()
        {
            Vector3 start = _player.transform.position;

            Hold(Key.W);
            yield return new WaitForSeconds(0.5f);
            Hold();
            yield return null;

            Vector3 moved = _player.transform.position - start;
            moved.y = 0f;
            Assert.That(moved.magnitude, Is.GreaterThan(1f));
        }

        [UnityTest]
        public IEnumerator MovingTheMouse_TurnsTheCamera()
        {
            float startYaw = _player.CameraTarget.eulerAngles.y;

            InputSystem.QueueStateEvent(_mouse, new MouseState { delta = new Vector2(200f, 0f) });
            yield return null;
            yield return null;
            InputSystem.QueueStateEvent(_mouse, new MouseState());
            yield return null;

            Assert.That(Mathf.Abs(Mathf.DeltaAngle(startYaw, _player.CameraTarget.eulerAngles.y)), Is.GreaterThan(1f));
        }

        [UnityTest]
        public IEnumerator Escape_FreesTheCursorAndStopsInput_UntilAClick()
        {
            yield return Tap(Key.Escape);

            Vector3 start = _player.transform.position;
            Hold(Key.W);
            yield return new WaitForSeconds(0.3f);
            Hold();
            yield return null;
            Assert.That(Vector3.Distance(start, _player.transform.position), Is.LessThan(0.05f), "Input should stop after Escape.");

            InputSystem.QueueStateEvent(_mouse, new MouseState().WithButton(MouseButton.Left));
            yield return null;
            yield return null;
            InputSystem.QueueStateEvent(_mouse, new MouseState());
            yield return null;

            Hold(Key.W);
            yield return new WaitForSeconds(0.3f);
            Hold();
            yield return null;
            Assert.That(Vector3.Distance(start, _player.transform.position), Is.GreaterThan(0.3f), "A click should bring input back.");
        }

        [UnityTest]
        public IEnumerator PressingSpace_MakesThePlayerJump()
        {
            float startHeight = _player.transform.position.y;
            float peak = startHeight;

            Hold(Key.Space);
            float end = Time.realtimeSinceStartup + 0.4f;
            while (Time.realtimeSinceStartup < end)
            {
                peak = Mathf.Max(peak, _player.transform.position.y);
                yield return null;
            }
            Hold();

            Assert.That(peak - startHeight, Is.GreaterThan(0.3f));
        }

        [UnityTest]
        public IEnumerator PressingV_SwitchesToFirstPersonAndHidesTheBody()
        {
            yield return Tap(Key.V);
            Assert.That(_player.Zoom.IsFirstPerson, Is.True);

            yield return new WaitForSeconds(1f);
            Assert.That(_player.IsBodyVisible, Is.False);

            yield return Tap(Key.V);
            Assert.That(_player.Zoom.IsFirstPerson, Is.False);

            yield return new WaitForSeconds(1f);
            Assert.That(_player.IsBodyVisible, Is.True);
        }

        [UnityTest]
        public IEnumerator ScrollingAllTheWayIn_BecomesFirstPerson()
        {
            float start = _player.Zoom.Distance;

            yield return ScrollIn(1f);
            Assert.That(_player.Zoom.Distance, Is.LessThan(start));

            for (int i = 0; i < 10; i++)
                yield return ScrollIn(1f);

            Assert.That(_player.Zoom.IsFirstPerson, Is.True);
        }

        [UnityTest]
        public IEnumerator InFirstPerson_TheCameraReachesThePlayersEyes()
        {
            yield return Tap(Key.V);
            yield return new WaitForSeconds(1f);

            float distance = Vector3.Distance(Camera.main.transform.position, _player.CameraTarget.position);

            Assert.That(distance, Is.LessThan(0.1f));
        }

        [UnityTest]
        public IEnumerator RunningUpStairs_TheCameraEasesUpInsteadOfJolting()
        {
            // The arena's stairs span x = 10.5 to 13.5 from z = 4, climbing towards +Z (see MovementTestBuilder).
            // A jump-test block covers their x < 12 half, so the run uses the free half.
            _player.PlaceAt(new Vector3(13f, 0.05f, 2.5f), 0f);
            yield return new WaitForSeconds(0.3f);
            float restHeight = _player.CameraTarget.position.y - _player.transform.position.y;

            float fastestBodyRise = 0f, fastestCameraRise = 0f;
            float startHeight = _player.transform.position.y;
            float lastBody = startHeight, lastCamera = _player.CameraTarget.position.y;
            float climbStart = -1f, climbEnd = -1f, topHeight = 0f;
            Hold(Key.W);
            float end = Time.time + 1.6f;
            while (Time.time < end)
            {
                yield return null;
                float body = _player.transform.position.y, camera = _player.CameraTarget.position.y;
                if (Time.deltaTime > 0f)
                {
                    fastestBodyRise = Mathf.Max(fastestBodyRise, (body - lastBody) / Time.deltaTime);
                    fastestCameraRise = Mathf.Max(fastestCameraRise, (camera - lastCamera) / Time.deltaTime);
                }
                if (climbStart < 0f && body > startHeight + 0.01f)
                    climbStart = Time.time;
                if (body > topHeight + 0.01f)
                {
                    topHeight = body;
                    climbEnd = Time.time;
                }
                lastBody = body;
                lastCamera = camera;
            }
            Hold();
            yield return new WaitForSeconds(0.5f);

            // A smooth camera rises at about the stairs' average climb rate. The character's step-ups are
            // much faster than that average; the camera must stay close to it.
            float averageClimb = (topHeight - startHeight) / Mathf.Max(0.01f, climbEnd - climbStart);
            Assert.That(_player.transform.position.y, Is.GreaterThan(2f), "The player should have climbed the stairs.");
            Assert.That(fastestBodyRise, Is.GreaterThan(averageClimb * 2f), "The character jolts up each step; without that, this test proves nothing.");
            Assert.That(fastestCameraRise, Is.LessThan(averageClimb * 1.8f), $"The camera should ease up the steps, not jolt with the character (average climb {averageClimb:F1} m/s, character peak {fastestBodyRise:F1} m/s, camera peak {fastestCameraRise:F1} m/s).");
            Assert.That(_player.CameraTarget.position.y - _player.transform.position.y, Is.EqualTo(restHeight).Within(0.01f), "The camera should settle back at eye height.");
        }

        [UnityTest]
        public IEnumerator InThirdPerson_AWallPushesTheCameraInInsteadOfClippingThroughIt()
        {
            // A wall right behind the player would hide the view if the camera went through it.
            Vector3 behind = _player.transform.position - Vector3.forward * 1.2f + Vector3.up;
            GameObject wall = GameObject.CreatePrimitive(PrimitiveType.Cube);
            wall.transform.position = behind;
            wall.transform.localScale = new Vector3(20f, 6f, 0.5f);
            Physics.SyncTransforms();

            yield return new WaitForSeconds(1f);

            float cameraZ = Camera.main.transform.position.z;
            Object.Destroy(wall);

            Assert.That(cameraZ, Is.GreaterThan(behind.z), "The camera should stay on the player's side of the wall.");
        }

        // Owner, 4 Dec 2026: the view must never jitter while moving and looking around. These measure the
        // camera every frame, after it has moved, against what the mouse asked for.

        // Starting to run sideways turns the body towards the run; the view must not swing with it.
        [UnityTest]
        public IEnumerator StartingToRunSideways_TheCameraDoesNotSwing()
        {
            yield return new WaitForEndOfFrame();
            float startYaw = Camera.main.transform.eulerAngles.y;
            float worst = 0f;
            Hold(Key.D);
            for (int frame = 0; frame < 45; frame++)
            {
                yield return new WaitForEndOfFrame();
                worst = Mathf.Max(worst, Mathf.Abs(Mathf.DeltaAngle(startYaw, Camera.main.transform.eulerAngles.y)));
            }
            Hold();

            Assert.That(worst, Is.LessThan(0.05f), $"The view swung {worst:F2} degrees while the body turned to run sideways.");
        }

        // Running straight at full speed, the view glides: its speed doesn't wobble from frame to frame.
        [UnityTest]
        public IEnumerator RunningStraight_TheCameraMovesSmoothly()
        {
            Hold(Key.W);
            yield return new WaitForSeconds(0.6f);
            yield return new WaitForEndOfFrame();
            Vector3 last = Camera.main.transform.position;
            var speeds = new List<float>();
            for (int frame = 0; frame < 40; frame++)
            {
                yield return new WaitForEndOfFrame();
                Vector3 now = Camera.main.transform.position;
                speeds.Add(Vector3.Distance(now, last) / Mathf.Max(Time.unscaledDeltaTime, 0.0001f));
                last = now;
            }
            Hold();

            float average = speeds.Average();
            float wobble = speeds.Max(v => Mathf.Abs(v - average));
            Assert.That(average, Is.GreaterThan(3f), "The player should be running.");
            Assert.That(wobble, Is.LessThan(average * 0.15f), $"The view's speed wobbled by up to {wobble:F2} m/s around {average:F2} m/s.");
        }

        [UnityTest]
        public IEnumerator RunningAndLookingAround_TheCameraFollowsTheMouseExactly_InThirdPerson() => FollowTheMouse(firstPerson: false);

        [UnityTest]
        public IEnumerator RunningAndLookingAround_TheCameraFollowsTheMouseExactly_InFirstPerson() => FollowTheMouse(firstPerson: true);

        // A real hand moves the mouse a different amount every frame. Each frame the view must turn by exactly
        // that frame's movement, while the character runs and turns underneath it.
        private IEnumerator FollowTheMouse(bool firstPerson)
        {
            if (firstPerson)
            {
                yield return Tap(Key.V);
                yield return new WaitForSeconds(1f);
            }

            var settings = (PlayerCameraSettings)typeof(PlayerController).GetField("cameraSettings", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance).GetValue(_player);
            float degreesPerPixel = settings.LookSensitivity;
            float[] uneven = { 2f, 9f, 4f, 12f, 1f, 7f, 3f, 10f };
            var errors = new List<float>();

            Hold(Key.W, Key.D);
            yield return new WaitForEndOfFrame();
            float lastYaw = Camera.main.transform.eulerAngles.y;
            for (int frame = 0; frame < 96; frame++)
            {
                float pixels = uneven[frame % uneven.Length];
                InputSystem.QueueStateEvent(_mouse, new MouseState { delta = new Vector2(pixels, 0f) });
                yield return new WaitForEndOfFrame();
                float yaw = Camera.main.transform.eulerAngles.y;
                errors.Add(Mathf.Abs(Mathf.DeltaAngle(lastYaw, yaw) - pixels * degreesPerPixel));
                lastYaw = yaw;
            }
            Hold();
            InputSystem.QueueStateEvent(_mouse, new MouseState());

            Assert.That(errors.Max(), Is.LessThan(0.05f),
                $"The view turned up to {errors.Max():F2} degrees more or less than the mouse asked (average {errors.Average():F3}).");
        }
    }
}
