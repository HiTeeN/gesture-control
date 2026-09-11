/**
 * Video module: handles the streaming image element and fullscreen.
 */
const VideoModule = (function() {
    'use strict';

    let _imgElement = null;
    let _container = null;
    let _fullscreenControls = null;

    function init(imgElement) {
        _imgElement = imgElement;
        _imgElement.onerror = function() {
            console.warn('[Video] Failed to load frame');
        };
        _container = document.getElementById('video-container');
        _fullscreenControls = document.getElementById('fullscreen-controls');
    }

    function setFullscreen(isFullscreen) {
        if (_container) {
            if (isFullscreen) {
                _container.classList.add('fullscreen');
                if (_fullscreenControls) _fullscreenControls.style.display = 'flex';
            } else {
                _container.classList.remove('fullscreen');
                if (_fullscreenControls) _fullscreenControls.style.display = 'none';
            }
        }
    }

    return { init, setFullscreen };
})();
