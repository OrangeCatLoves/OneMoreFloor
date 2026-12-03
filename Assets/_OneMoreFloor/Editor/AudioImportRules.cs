using UnityEditor;
using UnityEngine;

namespace OneMoreFloor.EditorTools
{
    /// <summary>
    /// Import settings for the game's sound effects (Assets/_OneMoreFloor/Audio): mono, and decompressed when
    /// loaded, so a short effect starts the moment it is played.
    /// </summary>
    public sealed class AudioImportRules : AssetPostprocessor
    {
        private const string Folder = "Assets/_OneMoreFloor/Audio/";

        private void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith(Folder))
                return;
            var importer = (AudioImporter)assetImporter;
            importer.forceToMono = true;
            AudioImporterSampleSettings settings = importer.defaultSampleSettings;
            settings.loadType = AudioClipLoadType.DecompressOnLoad;
            settings.compressionFormat = AudioCompressionFormat.Vorbis;
            importer.defaultSampleSettings = settings;
        }
    }
}
