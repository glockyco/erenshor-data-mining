// The parts of Unity that the mod's classes read, without the engine.
namespace UnityEngine
{
    public enum KeyCode
    {
        None,
        J,
        K,
        L,
        P,
    }

    public static class Input
    {
        public static bool GetKey(KeyCode key) => false;

        public static bool GetKeyDown(KeyCode key) => false;
    }

    /// <summary>The game's clock. Tests move it by hand.</summary>
    public static class Time
    {
        public static float realtimeSinceStartup;
        public static float deltaTime;
        public static int frameCount;
    }

    public static class Mathf
    {
        public static int RoundToInt(float value) => (int)MathF.Round(value);

        public static float Max(float a, float b) => MathF.Max(a, b);

        public static float Clamp01(float value) => Math.Clamp(value, 0f, 1f);

        public static float Clamp(float value, float min, float max) => Math.Clamp(value, min, max);
    }

    public struct Vector3 : IEquatable<Vector3>
    {
        public float x;
        public float y;
        public float z;

        public Vector3(float x, float y, float z)
        {
            this.x = x;
            this.y = y;
            this.z = z;
        }

        public static Vector3 zero => default;
        public static Vector3 up => new(0f, 1f, 0f);
        public readonly float sqrMagnitude => x * x + y * y + z * z;
        public readonly float magnitude => MathF.Sqrt(sqrMagnitude);
        public readonly Vector3 normalized => magnitude > 1e-5f ? this * (1f / magnitude) : zero;

        public static float Distance(Vector3 a, Vector3 b) => (a - b).magnitude;

        public static Vector3 operator +(Vector3 a, Vector3 b) =>
            new(a.x + b.x, a.y + b.y, a.z + b.z);

        public static Vector3 operator -(Vector3 a, Vector3 b) =>
            new(a.x - b.x, a.y - b.y, a.z - b.z);

        public static Vector3 operator *(Vector3 a, float factor) =>
            new(a.x * factor, a.y * factor, a.z * factor);

        public static bool operator ==(Vector3 a, Vector3 b) => (a - b).sqrMagnitude < 1e-10f;

        public static bool operator !=(Vector3 a, Vector3 b) => !(a == b);

        public readonly bool Equals(Vector3 other) =>
            x.Equals(other.x) && y.Equals(other.y) && z.Equals(other.z);

        public override readonly bool Equals(object? obj) => obj is Vector3 other && Equals(other);

        public override readonly int GetHashCode() => HashCode.Combine(x, y, z);
    }

    /// <summary>A destroyed object equals null, as in Unity.</summary>
    public class Object
    {
        private static int _nextId;
        private readonly int _id = Interlocked.Increment(ref _nextId);
        private bool _destroyed;

        /// <summary>Everything in the scene, also what is switched off.</summary>
        public static List<Object> SceneObjects { get; } = [];

        public virtual string name { get; set; } = "";

        public int GetInstanceID() => _id;

        public static T[] FindObjectsOfType<T>()
            where T : Object => FindObjectsOfType<T>(includeInactive: false);

        public static T[] FindObjectsOfType<T>(bool includeInactive)
            where T : Object =>
            SceneObjects
                .OfType<T>()
                .Where(found =>
                    includeInactive
                    || found is not Component { gameObject.activeInHierarchy: false }
                )
                .ToArray();

        public static void Destroy(Object target)
        {
            if (!target._destroyed)
                SceneObjects.Remove(target);
            target._destroyed = true;
            if (target is GameObject body)
                foreach (var component in body.Components.Values)
                    Destroy(component);
        }

        public static bool operator ==(Object? a, Object? b) =>
            ReferenceEquals(a, b) || (a?._destroyed ?? true) && (b?._destroyed ?? true);

        public static bool operator !=(Object? a, Object? b) => !(a == b);

        public override bool Equals(object? obj) => ReferenceEquals(this, obj);

        public override int GetHashCode() => _id;
    }

    public class Transform : Component
    {
        public Vector3 position;
        public Vector3 localScale = new(1f, 1f, 1f);
    }

    public struct SceneReference
    {
        public string name;
    }

    public sealed class GameObject : Object
    {
        public bool activeInHierarchy = true;
        public SceneReference scene;
        public Transform transform { get; }
        public Dictionary<Type, Component> Components { get; } = new();

        public GameObject() => transform = new Transform { gameObject = this };

        public T? GetComponent<T>()
            where T : Component =>
            Components.TryGetValue(typeof(T), out var component) ? (T)component : null;

        public T Add<T>(T component)
            where T : Component
        {
            component.gameObject = this;
            Components[typeof(T)] = component;
            return component;
        }
    }

    public class Component : Object
    {
        private GameObject? _gameObject;
        public GameObject gameObject
        {
            get => _gameObject ??= new GameObject();
            set => _gameObject = value;
        }

        public override string name
        {
            get => gameObject.name;
            set => gameObject.name = value;
        }
        public Transform transform => gameObject.transform;

        public T? GetComponent<T>()
            where T : Component => gameObject.GetComponent<T>();
    }

    public sealed class Camera : Component;

    public sealed class CapsuleCollider : Component
    {
        public float height;
    }

    public sealed class MeshRenderer : Component
    {
        public bool enabled = true;
    }
}

namespace UnityEngine.AI
{
    public enum NavMeshPathStatus
    {
        PathComplete,
        PathPartial,
        PathInvalid,
    }

    public struct NavMeshHit
    {
        public Vector3 position;
    }

    public sealed class NavMeshPath
    {
        public NavMeshPathStatus status;

        public void ClearCorners() => status = NavMeshPathStatus.PathInvalid;
    }

    /// <summary>A zone in which every place can be walked to.</summary>
    public static class NavMesh
    {
        public const int AllAreas = -1;

        public static bool SamplePosition(
            Vector3 source,
            out NavMeshHit hit,
            float maxDistance,
            int areaMask
        )
        {
            hit = new NavMeshHit { position = source };
            return true;
        }

        /// <summary>How often the mod searched a path, which takes long in the game.</summary>
        public static int Paths;

        public static bool CalculatePath(
            Vector3 source,
            Vector3 target,
            int areaMask,
            NavMeshPath path
        )
        {
            Paths++;
            path.status = NavMeshPathStatus.PathComplete;
            return true;
        }
    }
}
