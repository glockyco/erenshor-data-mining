// The repository holds Lunaris only as a reference assembly, which can't run.
namespace Lunaris
{
    public interface ILog
    {
        void LogDebug(string message);
        void LogInfo(string message);
        void LogWarning(string message);
        void LogError(string message);
    }
}

namespace Lunaris.Config
{
    public interface IConfig
    {
        T Read<T>(string key, T defaultValue);
        void Write<T>(string key, T value);
        void SetDesc(string key, string description);
        void SetRange(string key, float min, float max);
        void SetSection(string key, string section);
        void Save();
        void OnChanged(string key, Action<object> callback);
    }
}
