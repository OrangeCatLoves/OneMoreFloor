using UnityEditor;
using UnityEngine;

namespace OneMoreFloor.EditorTools
{
    /// <summary>
    /// Import settings for the game's audio (Assets/_OneMoreFloor/Audio). Sound effects (SFX_*) are mono and
    /// decompressed when loaded, so a short effect starts the moment it is played. Music (MUS_*) keeps its stereo
    /// and streams from disk, so a long track doesn't sit decompressed in memory.
    /// </summary>
    public sealed class AudioImportRules : AssetPostprocessor
    {
        private const string Folder = "Assets/_OneMoreFloor/Audio/";

        private void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith(Folder))
                return;
            var importer = (AudioImporter)assetImporter;
            bool music = System.IO.Path.GetFileName(assetPath).StartsWith("MUS_");
            importer.forceToMono = !music;
            AudioImporterSampleSettings settings = importer.defaultSampleSettings;
            settings.loadType = music ? AudioClipLoadType.Streaming : AudioClipLoadType.DecompressOnLoad;
            settings.compressionFormat = AudioCompressionFormat.Vorbis;
            importer.defaultSampleSettings = settings;
        }
    }
}
