class SimplifiedAudioMonitor {
    constructor(proctoring) {
        this.proctoring = proctoring;
        this.audioContext = null;
        this.audioAnalyser = null;
        this.audioSource = null;
        this.monitoringTimer = null;
        this.isActive = false;
        this.currentLevel = 0;
        this.voiceWarningCount = 0;
        this.lastVoiceDetectionTime = 0;
    }

    async initialize() {
        console.log('🎤 Initializing simplified audio monitoring...');
        
        try {
            // Check if we have audio tracks
            const audioTracks = this.proctoring.stream.getAudioTracks();
            if (audioTracks.length === 0) {
                console.warn('No audio tracks available');
                return false;
            }

            // Create audio context
            this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
            
            // Handle suspended context
            if (this.audioContext.state === 'suspended') {
                await this.audioContext.resume();
            }

            // Create analyser
            this.audioAnalyser = this.audioContext.createAnalyser();
            this.audioAnalyser.fftSize = 2048;
            this.audioAnalyser.smoothingTimeConstant = 0.3;

            // Create source and connect
            this.audioSource = this.audioContext.createMediaStreamSource(this.proctoring.stream);
            this.audioSource.connect(this.audioAnalyser);

            console.log('✅ Audio monitoring initialized successfully');
            this.startMonitoring();
            return true;

        } catch (error) {
            console.error('❌ Audio initialization failed:', error);
            return false;
        }
    }

    startMonitoring() {
        this.isActive = true;
        this.monitoringTimer = setInterval(() => {
            this.analyzeAudio();
        }, 500);
    }

    analyzeAudio() {
        if (!this.audioAnalyser || !this.isActive) return;

        const bufferLength = this.audioAnalyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);
        this.audioAnalyser.getByteFrequencyData(dataArray);

        // Calculate audio level
        const sum = dataArray.reduce((a, b) => a + b, 0);
        this.currentLevel = sum / bufferLength / 255;

        // Update display
        this.updateDisplay();

        // Check for background voices (simple threshold-based detection)
        if (this.currentLevel > 0.1 && this.shouldTriggerViolation()) {
            this.handleVoiceViolation();
        }
    }

    shouldTriggerViolation() {
        const now = Date.now();
        const cooldownPeriod = 10000; // 10 seconds
        
        if (now - this.lastVoiceDetectionTime < cooldownPeriod) {
            return false;
        }

        // Simple pattern: sustained audio above threshold
        return this.currentLevel > 0.15;
    }

    handleVoiceViolation() {
        this.lastVoiceDetectionTime = Date.now();
        this.voiceWarningCount++;

    console.log(`🚨 Voice violation ${this.voiceWarningCount}/${this.proctoring.settings.voiceWarningThreshold}`);

        // Update counter in UI
        this.updateViolationCounter();

        // Check for termination
        if (this.voiceWarningCount >= this.proctoring.settings.voiceWarningThreshold) {
            console.log('🔴 TERMINATING INTERVIEW - Voice violations exceeded');
            this.proctoring.handleInterviewTermination(
                `Interview terminated: ${this.voiceWarningCount} audio violations detected.`
            );
        }
    }

    updateDisplay() {
        const percentage = (this.currentLevel * 100).toFixed(1);
        
        // Update audio level display
        const audioElements = document.querySelectorAll('[id*="audio-status"], [class*="audio-status"]');
        audioElements.forEach(element => {
            if (element.textContent && element.textContent.includes('Audio:')) {
                element.textContent = `Audio: ${percentage}%`;
            }
        });

        // Also update any elements showing "0.0%"
        document.querySelectorAll('*').forEach(element => {
            if (element.textContent && element.textContent.match(/Audio:\s*0\.0%/)) {
                element.textContent = `Audio: ${percentage}%`;
            }
        });
    }

    updateViolationCounter() {
        const voiceCountElement = document.getElementById('voice-violation-count');
        if (voiceCountElement) {
            voiceCountElement.textContent = this.voiceWarningCount;
            voiceCountElement.style.color = this.voiceWarningCount > 0 ? '#dc3545' : '#666';
        }
    }

    stop() {
        this.isActive = false;
        if (this.monitoringTimer) {
            clearInterval(this.monitoringTimer);
            this.monitoringTimer = null;
        }
        if (this.audioSource) {
            this.audioSource.disconnect();
        }
        if (this.audioContext) {
            this.audioContext.close();
        }
    }

    // Test function
    forceViolation() {
        console.log('🧪 Forcing violation for testing...');
        this.handleVoiceViolation();
    }
}

// Export for use
window.SimplifiedAudioMonitor = SimplifiedAudioMonitor;