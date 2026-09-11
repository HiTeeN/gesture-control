/**
 * Chart.js real-time charts for FPS, Latency, Quality, Hand Detection Rate.
 */
const ChartsModule = (function() {
    'use strict';

    const MAX_POINTS = 60;
    const charts = {};

    const chartDefaults = {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 0 },
        plugins: {
            legend: { display: false },
        },
        scales: {
            x: { display: false },
            y: {
                beginAtZero: true,
                grid: { color: 'rgba(255,255,255,0.05)' },
                ticks: { color: '#888', font: { size: 10 } },
            },
        },
        elements: {
            point: { radius: 0 },
            line: { borderWidth: 2, tension: 0.3 },
        },
    };

    function makeConfig(label, color, yMax) {
        return {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: label,
                    data: [],
                    borderColor: color,
                    backgroundColor: color + '22',
                    fill: true,
                }],
            },
            options: {
                ...chartDefaults,
                scales: {
                    ...chartDefaults.scales,
                    y: {
                        ...chartDefaults.scales.y,
                        suggestedMax: yMax,
                    },
                },
            },
        };
    }

    function init() {
        charts.fps = new Chart(
            document.getElementById('chart-fps'),
            makeConfig('FPS', '#22c55e', 35)
        );
        charts.latency = new Chart(
            document.getElementById('chart-latency'),
            makeConfig('Latency (ms)', '#f59e0b', 50)
        );
        charts.quality = new Chart(
            document.getElementById('chart-quality'),
            makeConfig('Detection Quality', '#3b82f6', 1.0)
        );
        charts.handRate = new Chart(
            document.getElementById('chart-hand-rate'),
            makeConfig('Hand Detection %', '#a855f7', 1.0)
        );
    }

    function pushDataPoint(metrics) {
        const now = new Date().toLocaleTimeString();
        _push(charts.fps, now, metrics.fps_avg || 0);
        _push(charts.latency, now, metrics.latency_avg || 0);
        _push(charts.quality, now, metrics.quality_avg || 0);
        _push(charts.handRate, now, metrics.hand_detection_rate || 0);
    }

    function _push(chart, label, value) {
        chart.data.labels.push(label);
        chart.data.datasets[0].data.push(value);
        if (chart.data.labels.length > MAX_POINTS) {
            chart.data.labels.shift();
            chart.data.datasets[0].data.shift();
        }
        chart.update('none');
    }

    return { init, pushDataPoint };
})();
