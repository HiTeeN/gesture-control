/**
 * Main application: connects SocketIO, dispatches to sub-modules.
 */
(function() {
    'use strict';

    var socket = io();

    // Connection status
    var pillConnection = document.getElementById('pill-connection');

    socket.on('connect', function() {
        pillConnection.innerHTML = '<span class="status-dot dot-green"></span>Connected';
        console.log('[WS] Connected');
    });

    socket.on('disconnect', function() {
        pillConnection.innerHTML = '<span class="status-dot dot-red"></span>Disconnected';
        console.log('[WS] Disconnected');
    });

    // State snapshot on connect
    socket.on('state_snapshot', function(data) {
        if (data.config) {
            SettingsModule.applyConfigToUI(data.config);
        }
        if (data.metrics) {
            updateMetricsDisplay(data.metrics);
        }
        if (data.gesture_state) {
            updateGesturePill(data.gesture_state);
        }
        if (data.controller_status) {
            updateControllerStatus(data.controller_status);
        }
        if (data.fullscreen) {
            VideoModule.setFullscreen(data.fullscreen);
        }
    });

    // Video frames
    var videoStream = document.getElementById('video-stream');
    socket.on('video_frame', function(data) {
        videoStream.src = 'data:image/jpeg;base64,' + data.image;
    });

    // Metrics update (2 Hz)
    socket.on('metrics_update', function(data) {
        if (data.metrics) {
            updateMetricsDisplay(data.metrics);
        }
        if (data.gesture) {
            updateGesturePill(data.gesture);
        }
        if (data.controller) {
            updateControllerStatus(data.controller);
        }

        if (data.metrics) {
            ChartsModule.pushDataPoint(data.metrics);
        }
    });

    // Config acknowledgment
    socket.on('config_updated', function(data) {
        if (!data.success) {
            console.warn('[WS] Config update failed:', data);
        }
    });

    // Action results
    socket.on('action_result', function(data) {
        console.log('[WS] Action result:', data);
        if (data.action === 'toggle_fullscreen') {
            VideoModule.setFullscreen(data.state);
        }
    });

    // UI Update Functions

    function updateMetricsDisplay(metrics) {
        var fpsEl = document.getElementById('m-fps');
        var latEl = document.getElementById('m-latency');
        var qualEl = document.getElementById('m-quality');
        var handEl = document.getElementById('m-hand-rate');

        if (fpsEl) fpsEl.textContent = metrics.fps != null ? metrics.fps.toFixed(1) : '--';
        if (latEl) latEl.textContent = metrics.latency_ms != null ? metrics.latency_ms.toFixed(1) : '--';
        if (qualEl) qualEl.textContent = metrics.detection_quality != null
            ? (metrics.detection_quality * 100).toFixed(0) + '%' : '--%';
        if (handEl) handEl.textContent = metrics.hand_detection_rate != null
            ? (metrics.hand_detection_rate * 100).toFixed(0) + '%' : '--%';

        var ovFps = document.getElementById('overlay-fps');
        var ovLat = document.getElementById('overlay-latency');
        var ovGesture = document.getElementById('overlay-gesture');
        if (ovFps) ovFps.textContent = metrics.fps != null ? metrics.fps.toFixed(0) + ' FPS' : '--';
        if (ovLat) ovLat.textContent = metrics.latency_ms != null ? metrics.latency_ms.toFixed(0) + ' ms' : '--';
        if (ovGesture) ovGesture.textContent = metrics.gesture || '';
    }

    function updateGesturePill(gesture) {
        var pill = document.getElementById('pill-gesture');
        if (!pill) return;
        var type = gesture.type || 'none';
        pill.innerHTML = '<span class="status-dot ' + (type !== 'none' ? 'dot-green' : 'dot-gray') + '"></span>' + type.toUpperCase();

        // Log gesture changes
        if (type !== 'none') {
            var log = document.getElementById('gesture-log');
            if (log) {
                var entry = document.createElement('div');
                entry.className = 'gesture-log-entry';
                var now = new Date();
                var ts = now.toLocaleTimeString('en-US', { hour12: false });
                var ms = String(now.getMilliseconds()).padStart(3, '0');
                var name = type.toUpperCase();
                entry.innerHTML = '<span class="timestamp">' + ts + '.' + ms + '</span> <span class="gesture-name">' + name + '</span>';
                log.insertBefore(entry, log.firstChild);
                while (log.children.length > 50) {
                    log.removeChild(log.lastChild);
                }
            }
        }
    }

    function updateControllerStatus(status) {
        if (!status) return;
        var pillMode = document.getElementById('pill-mode');
        var pillHand = document.getElementById('pill-hand');
        var handRate = document.getElementById('m-hand-rate');

        if (pillMode) {
            pillMode.innerHTML = '<span class="status-dot ' + (status.mode === 'keyboard' ? 'dot-purple' : 'dot-blue') + '"></span>' + (status.mode || 'mouse').toUpperCase();
        }
        if (pillHand && handRate) {
            // Update hand pill based on detection rate
            var handRateVal = handRate.textContent;
            var detected = handRateVal !== '--%' && !handRateVal.includes('%');
            if (!isNaN(parseFloat(handRateVal))) {
                pillHand.innerHTML = '<span class="status-dot ' + (parseFloat(handRateVal) > 0 ? 'dot-green' : 'dot-red') + '"></span>Detected';
            }
        }
    }

    // Button handlers
    document.getElementById('btn-toggle-hud').addEventListener('click', function() {
        socket.emit('action', { type: 'toggle_hud' });
    });
    document.getElementById('btn-toggle-debug').addEventListener('click', function() {
        socket.emit('action', { type: 'toggle_debug' });
    });
    document.getElementById('btn-toggle-landmarks').addEventListener('click', function() {
        socket.emit('action', { type: 'toggle_landmarks' });
    });
    document.getElementById('btn-fullscreen').addEventListener('click', function() {
        socket.emit('action', { type: 'toggle_fullscreen' });
    });
    document.getElementById('btn-exit-fullscreen').addEventListener('click', function() {
        socket.emit('action', { type: 'toggle_fullscreen' });
        document.documentElement.requestFullscreen();
        if (document.fullscreenElement) {
            document.exitFullscreen();
        }
    });
    document.getElementById('btn-reset-filter').addEventListener('click', function() {
        socket.emit('action', { type: 'reset_filter' });
    });

    // Exit fullscreen on ESC key
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && document.fullscreenElement) {
            document.exitFullscreen();
            socket.emit('action', { type: 'toggle_fullscreen' });
        }
    });

    // Scan cameras on load
    fetch('/api/cameras')
        .then(r => r.json())
        .then(data => {
            window._availableCameras = data.cameras || [];
            console.log('[Cameras] Detected:', window._availableCameras);
        })
        .catch(err => console.warn('[Cameras] Scan failed:', err));

    // Quick camera backend selector
    document.getElementById('cfg-camera-backend').addEventListener('change', function() {
        socket.emit('update_config', {
            section: 'camera',
            field: 'backend',
            value: this.value,
        });
    });

    // Scan cameras button
    document.getElementById('btn-scan-cameras').addEventListener('click', function() {
        fetch('/api/cameras')
            .then(r => r.json())
            .then(data => {
                const cameras = data.cameras || [];
                const listEl = document.getElementById('camera-list');
                if (listEl) {
                    listEl.textContent = cameras.map(c => c.name || c.device).join(', ') || 'None found';
                }
                window._availableCameras = cameras;
                console.log('[Cameras] Scan result:', cameras);
            })
            .catch(err => console.warn('[Cameras] Scan failed:', err));
    });

    // Initialize sub-modules
    ChartsModule.init();
    SettingsModule.init(socket);
    VideoModule.init(document.getElementById('video-stream'));

})();
