/**
 * Settings panel: reads config values into UI, sends changes to server.
 */
const SettingsModule = (function() {
    'use strict';

    let _socket = null;

    function init(socket) {
        _socket = socket;

        // Tab switching
        document.querySelectorAll('.stab').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.stab').forEach(b => b.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
                btn.classList.add('active');
                document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
            });
        });

        // Bind all range inputs (sliders)
        document.querySelectorAll('input[type="range"]').forEach(input => {
            input.addEventListener('input', () => _onRangeInput(input));
            input.addEventListener('change', () => _sendConfigChange(input));
        });

        // Bind all checkbox/switch inputs
        document.querySelectorAll('input[type="checkbox"][data-section]').forEach(input => {
            input.addEventListener('change', () => _sendConfigChange(input));
        });

        // Bind number inputs
        document.querySelectorAll('input[type="number"][data-section]').forEach(input => {
            input.addEventListener('change', () => _sendConfigChange(input));
        });
    }

    function _onRangeInput(input) {
        const output = input.parentElement.querySelector('output');
        if (output) {
            output.value = input.value;
        }
    }

    function _sendConfigChange(input) {
        const section = input.dataset.section;
        const field = input.dataset.field;
        let value;
        if (input.type === 'checkbox') {
            value = input.checked;
        } else if (input.type === 'number') {
            value = parseInt(input.value, 10);
        } else if (input.type === 'range') {
            value = parseFloat(input.value);
        } else {
            value = input.value;
        }

        if (_socket) {
            _socket.emit('update_config', {
                section: section,
                field: field,
                value: value,
            });
        }
        console.log('[Settings] ' + section + '.' + field + ' = ' + value);
    }

    function applyConfigToUI(config) {
        document.querySelectorAll('[data-section][data-field]').forEach(input => {
            const section = input.dataset.section;
            const field = input.dataset.field;
            if (config[section] && config[section][field] !== undefined) {
                const val = config[section][field];
                if (input.type === 'checkbox') {
                    input.checked = !!val;
                } else {
                    input.value = val;
                    const output = input.parentElement.querySelector('output');
                    if (output) output.value = val;
                }
            }
        });
    }

    return { init, applyConfigToUI };
})();
