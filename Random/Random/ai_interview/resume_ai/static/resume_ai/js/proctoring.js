class InterviewProctoring {
    constructor(sessionId, settings = {}) {
        this.sessionId = sessionId;
        this.settings = {
            detectionInterval: 5000, // Check every 5 seconds (reduced load)
            baselineSetup: true,
            autoTerminate: true,
            warningThreshold: 3,
            voiceWarningThreshold: 10, // 10 warnings for voice violations
            audioDetectionEnabled: true, // Enable background voice detection
            warningCooldownTime: 20000, // 20 second cooldown between same warning types
            
            // New audio recovery settings with defaults
            autoRecoveryEnabled: true, // Enable auto-recovery by default
            preventAudioMuting: false, // Don't prevent muting by default
            forceAudioUnmute: false, // Don't force unmute by default
            audioTrackRecovery: false, // Don't enable track recovery by default
            suppressAudioWarnings: false, // Show audio warnings by default
            
            maxVisualViolations: 20,
            ...settings
        };
        
        // State variables
        this.isActive = false;
        this.videoElement = null;
        this.canvasElement = null;
        this.stream = null;
        this.detectionTimer = null;
        this.baselineSetup = false;
        this.violationCount = 0;
        this.currentWarnings = [];
        this.warningCooldowns = {}; // Track warning cooldowns to prevent spam
    this.objectWarningMessage = null;
    this.yoloPersonCount = 0;
        
        // Audio monitoring variables
        this.audioContext = null;
        this.audioAnalyser = null;
        this.audioSource = null;
        this.voiceWarningCount = 0;
        this.audioMonitoringTimer = null;
        this.initializationTime = Date.now();
        this.lastAudioLevels = [];
        this.voiceDetectionSensitivity = 0.3; // Adjust sensitivity for background voice detection
        this.lastAudioLogTime = 0;
        this.lastVoiceDetectionTime = 0;
        this.audioLogCounter = 0;
        this.audioHealthCheckTimer = null;
        
        // UI elements
        this.statusIndicator = null;
        this.warningContainer = null;
        this.violationLog = null;
        
        this.init();
    }
    
    async init() {
        console.log('🎬 Initializing Interview Proctoring System...');
        console.log('📋 Session ID:', this.sessionId);
        console.log('⚙️ Settings:', this.settings);
        
        try {
            // Create UI elements
            console.log('📺 Creating proctoring UI...');
            this.createUI();
            
            // Request camera permissions
            console.log('📷 Requesting camera permissions...');
            await this.requestCameraPermission();
            
            // Start proctoring
            console.log('▶️ Starting proctoring monitoring...');
            await this.startProctoring();
            
            // Warning system ready (auto-testing disabled for production use)
            
            console.log('✅ Interview Proctoring System fully initialized');
            
            // Run initial system check (suppressed during startup to avoid false warnings)
            setTimeout(() => {
                console.log('🔍 Running post-initialization system check...');
                this.runSystemHealthCheck(true); // Suppress warnings during initial startup
            }, 3000);
            
            // Update main page proctoring notification if function exists
            if (window.updateProctoringNotification) {
                window.updateProctoringNotification('active');
            }
            
        } catch (error) {
            console.error('❌ Failed to initialize proctoring:', error);
            this.showError('Failed to initialize camera monitoring. Please refresh and try again.');
            
            // Update main page proctoring notification if function exists
            if (window.updateProctoringNotification) {
                window.updateProctoringNotification('error');
            }
        }
    }
    
    createUI() {
        // Remove any existing proctoring container to prevent duplicates
        const existingContainer = document.getElementById('proctoring-container');
        if (existingContainer) {
            existingContainer.remove();
        }
        
        // Create simplified proctoring container - ONLY camera feed
        const container = document.createElement('div');
        container.id = 'proctoring-container';
        container.style.cssText = `
            position: fixed;
            top: 70px;
            right: 10px;
            z-index: 10000;
            background: transparent;
            border-radius: 12px;
            padding: 5px;
            font-family: Arial, sans-serif;
            max-width: 280px;
        `;
        
        // ONLY video preview (no status indicators, no buttons, no counters)
        const videoContainer = document.createElement('div');
        videoContainer.style.cssText = 'text-align: center;';
        videoContainer.innerHTML = `
            <video id="proctoring-video" autoplay muted style="
                width: 100%; 
                max-width: 250px;
                height: 140px; 
                border-radius: 8px; 
                border: 2px solid #28a745;
                object-fit: cover;
                background: #000;
                box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
            "></video>
            <canvas id="proctoring-canvas" style="display: none;"></canvas>
        `;
        container.appendChild(videoContainer);
        
        document.body.appendChild(container);
        
        // Get references
        this.videoElement = document.getElementById('proctoring-video');
        this.canvasElement = document.getElementById('proctoring-canvas');
        
        // Set warning container to null since we removed it
        this.warningContainer = null;
    }
    
    async requestCameraPermission() {
        console.log('Requesting camera and microphone permissions...');
        
        try {
            // Pre-flight check for microphone availability
            if (this.settings.audioDetectionEnabled) {
                await this.checkAudioDeviceAvailability();
            }
            
            this.stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 640 },
                    height: { ideal: 480 },
                    facingMode: 'user'
                },
                audio: this.settings.audioDetectionEnabled ? {
                    // Enhanced audio constraints to prevent muting issues
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                    sampleRate: 44100,
                    channelCount: 1
                } : false
            });
            
            this.videoElement.srcObject = this.stream;
            console.log('Camera access granted');
            
            // Verify audio tracks are working
            if (this.settings.audioDetectionEnabled) {
                await this.verifyAudioTracks();
                await this.initializeAudioMonitoring();
            }
            
        } catch (error) {
            console.error('Camera/microphone access denied:', error);
            
            // Provide specific error messages based on the error type
            if (error.name === 'NotAllowedError') {
                throw new Error('Camera and microphone permissions were denied. Please allow access and refresh the page.');
            } else if (error.name === 'NotFoundError') {
                throw new Error('No camera or microphone device found. Please connect a microphone and camera.');
            } else if (error.name === 'NotReadableError') {
                throw new Error('Camera or microphone is already in use by another application.');
            } else {
                throw new Error('Camera and microphone access are required for interview monitoring');
            }
        }
    }

    async checkAudioDeviceAvailability() {
        try {
            console.log('🔍 Checking for available audio input devices...');
            
            if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) {
                throw new Error('Media device enumeration not supported');
            }
            
            const devices = await navigator.mediaDevices.enumerateDevices();
            const audioInputs = devices.filter(device => device.kind === 'audioinput');
            
            console.log(`🎤 Found ${audioInputs.length} audio input device(s):`, audioInputs.map(d => ({ 
                label: d.label || 'Unnamed device', 
                deviceId: d.deviceId 
            })));
            
            if (audioInputs.length === 0) {
                throw new Error('No microphone devices found');
            }
            
            // Check if we can get the default audio device
            const tempStream = await navigator.mediaDevices.getUserMedia({ 
                audio: { echoCancellation: true, noiseSuppression: true },
                video: false 
            });
            
            const audioTrack = tempStream.getAudioTracks()[0];
            if (audioTrack) {
                console.log(`✅ Default microphone accessible: ${audioTrack.label}`);
                tempStream.getTracks().forEach(track => track.stop());
            } else {
                throw new Error('Unable to access default microphone');
            }
            
        } catch (error) {
            console.error('❌ Audio device check failed:', error);
            throw new Error(`Microphone check failed: ${error.message}`);
        }
    }

    async verifyAudioTracks() {
        try {
            const audioTracks = this.stream.getAudioTracks();
            console.log(`🔍 Verifying ${audioTracks.length} audio track(s)...`);
            
            if (audioTracks.length === 0) {
                throw new Error('No audio tracks found in media stream');
            }
            
            let workingTracks = 0;
            audioTracks.forEach((track, index) => {
                console.log(`🎤 Track ${index}: ${track.label}, enabled: ${track.enabled}, state: ${track.readyState}, muted: ${track.muted}`);
                
                if (track.readyState === 'live' && track.enabled) {
                    workingTracks++;
                }
                
                // Enable any disabled tracks
                if (!track.enabled) {
                    track.enabled = true;
                    console.log(`✅ Enabled audio track ${index}`);
                }
            });
            
            if (workingTracks === 0) {
                throw new Error('No working audio tracks found');
            }
            
            console.log(`✅ Audio verification complete: ${workingTracks} working track(s)`);
            
        } catch (error) {
            console.error('❌ Audio track verification failed:', error);
            throw error;
        }
    }
    
    async startProctoring() {
        console.log('Starting proctoring...');
        
        try {
            // Initialize proctoring on server
            const response = await fetch(`/api/proctoring/start/${this.sessionId}/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            const data = await response.json();
            
            if (!data.success) {
                throw new Error(data.error);
            }
            
            // Update settings from server
            if (data.settings) {
                this.updateSettingsFromServer(data.settings);
            }
            
            console.log('Proctoring started successfully');
            
            // Wait for video to be ready
            await this.waitForVideo();
            
            // Setup baseline if required
            if (this.settings.baselineSetup) {
                await this.setupBaseline();
            }
            
            // Start monitoring
            this.isActive = true;
            this.startMonitoring();
            
        } catch (error) {
            console.error('Failed to start proctoring:', error);
            throw error;
        }
    }
    
    async waitForVideo() {
        return new Promise((resolve) => {
            if (this.videoElement.readyState >= 2) {
                resolve();
            } else {
                this.videoElement.addEventListener('loadeddata', resolve, { once: true });
            }
        });
    }
    
    async initializeAudioMonitoring() {
        try {
            console.log('🎤 Initializing simplified audio monitoring...');
            
            // Skip if audio detection is disabled
            if (!this.settings.audioDetectionEnabled) {
                console.log('🔇 Audio detection disabled, skipping initialization');
                return;
            }
            
            // Check if we have a valid stream with audio track
            if (!this.stream) {
                console.warn('No media stream available for audio monitoring');
                return;
            }
            
            const audioTracks = this.stream.getAudioTracks();
            if (audioTracks.length === 0) {
                console.warn('No audio track found in media stream');
                return;
            }
            
            // Create audio context if it doesn't exist
            if (!this.audioContext) {
                this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
                console.log('✅ Audio context created');
            }
            
            // Resume audio context if suspended
            if (this.audioContext.state === 'suspended') {
                await this.audioContext.resume();
                console.log('✅ Audio context resumed');
            }
            
            // Create audio analyser
            this.audioAnalyser = this.audioContext.createAnalyser();
            this.audioAnalyser.fftSize = 2048;
            this.audioAnalyser.smoothingTimeConstant = 0.3;
            
            // Connect audio source
            const audioSource = this.audioContext.createMediaStreamSource(this.stream);
            audioSource.connect(this.audioAnalyser);
            
            console.log('✅ Audio monitoring components initialized');
            this.settings.audioDetectionEnabled = true;
            
            // Start the audio monitoring loop
            this.startContinuousAudioMonitoring();
            
        } catch (error) {
            console.error('❌ Audio monitoring initialization failed:', error);
            this.settings.audioDetectionEnabled = false;
        }
    }

    startContinuousAudioMonitoring() {
        if (this.audioMonitoringTimer) {
            clearInterval(this.audioMonitoringTimer);
        }

        this.audioMonitoringTimer = setInterval(() => {
            if (!this.settings.audioDetectionEnabled || !this.audioAnalyser) {
                return;
            }

            try {
                // Use existing comprehensive audio analysis instead of duplicate logic
                this.analyzeAudioForBackgroundVoices();

            } catch (error) {
                console.error('Audio monitoring error:', error);
                // Don't show technical error for minor issues - just log them
                this.audioErrorCount = (this.audioErrorCount || 0) + 1;
                
                // Only show error if it's persistent
                if (this.audioErrorCount > 5 && this.audioErrorCount % 5 === 0) {
                    console.warn(`Audio monitoring issues detected (${this.audioErrorCount} errors)`);
                }
            }
        }, 100); // Check every 100ms
    }

    updateAudioLevelDisplay(audioLevel) {
        const audioBar = document.getElementById('audioLevelBar');
        const audioText = document.getElementById('audioLevelText');
        
        if (audioBar) {
            audioBar.style.width = Math.min(audioLevel, 100) + '%';
            audioBar.style.backgroundColor = audioLevel > 50 ? '#ff4444' : '#44ff44';
        }
        
        if (audioText) {
            audioText.textContent = `Audio: ${audioLevel.toFixed(1)}%`;
        }
    }
    
    showInteractiveAudioMessage() {
        // Create a more prominent interactive message with a button
        const messageContainer = document.createElement('div');
        messageContainer.className = 'audio-activation-prompt';
        messageContainer.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
            z-index: 10000;
            max-width: 350px;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        `;
        
        messageContainer.innerHTML = `
            <div style="display: flex; align-items: center; margin-bottom: 15px;">
                <div style="font-size: 24px; margin-right: 10px;">🎤</div>
                <div style="font-weight: bold; font-size: 16px;">Audio Setup Required</div>
            </div>
            <div style="margin-bottom: 15px; line-height: 1.4;">
                Click the button below to activate audio monitoring for the interview.
            </div>
            <button id="activateAudioBtn" style="
                background: rgba(255,255,255,0.2);
                border: 2px solid white;
                color: white;
                padding: 12px 24px;
                border-radius: 25px;
                cursor: pointer;
                font-weight: bold;
                width: 100%;
                font-size: 14px;
                transition: all 0.3s ease;
            " onmouseover="this.style.background='rgba(255,255,255,0.3)'" 
               onmouseout="this.style.background='rgba(255,255,255,0.2)'">
                🚀 Activate Audio Monitoring
            </button>
        `;
        
        document.body.appendChild(messageContainer);
        
        // Add click handler to the button
        const activateBtn = document.getElementById('activateAudioBtn');
        activateBtn.addEventListener('click', async () => {
            try {
                await this.audioContext.resume();
                messageContainer.remove();
                this.showMessage('✅ Audio monitoring activated successfully!', 'success');
                this.completeAudioSetup();
            } catch (error) {
                console.error('❌ Failed to activate audio:', error);
                activateBtn.textContent = '❌ Activation Failed - Try Again';
                activateBtn.style.background = 'rgba(255,87,34,0.8)';
            }
        });
        
        // Auto-remove after 30 seconds if not clicked
        setTimeout(() => {
            if (document.body.contains(messageContainer)) {
                messageContainer.remove();
                this.showMessage('⚠️ Audio activation timeout. Please refresh if audio issues persist.', 'warning');
            }
        }, 30000);
    }

    completeAudioSetup() {
        try {
            console.log('🎤 Completing audio setup with active context...');
            
            if (!this.audioContext || this.audioContext.state !== 'running') {
                throw new Error(`Audio context not ready: ${this.audioContext?.state || 'null'}`);
            }
            
            if (!this.stream) {
                throw new Error('No media stream available');
            }
            
            // Verify audio tracks are still available and active
            const audioTracks = this.stream.getAudioTracks();
            if (audioTracks.length === 0) {
                throw new Error('No audio tracks available in stream');
            }
            
            // Log audio track states and fix audio issues
            audioTracks.forEach((track, index) => {
                console.log(`🎤 Audio track ${index}: enabled=${track.enabled}, readyState=${track.readyState}, muted=${track.muted}`);
                
                // Enable disabled tracks
                if (!track.enabled) {
                    track.enabled = true;
                    console.log(`✅ Enabled audio track ${index}`);
                }
                
                // Unmute muted tracks if configured
                if (track.muted && (this.settings.forceAudioUnmute || this.settings.preventAudioMuting)) {
                    // Note: track.muted is read-only, but we can try to prevent muting
                    console.log(`⚠️ Audio track ${index} is muted - this may affect detection`);
                    
                    // Add event listener to detect when track gets muted
                    track.addEventListener('mute', () => {
                        console.warn(`🔇 Audio track ${index} was muted`);
                        if (this.settings.audioTrackRecovery) {
                            setTimeout(() => this.attemptAudioTrackRecovery(index), 1000);
                        }
                    });
                    
                    track.addEventListener('unmute', () => {
                        console.log(`🔊 Audio track ${index} was unmuted`);
                    });
                }
            });
            
            // Create audio source from microphone stream
            this.audioSource = this.audioContext.createMediaStreamSource(this.stream);
            console.log('✅ Audio source created from media stream');
            
            // Create analyser node with optimized settings for voice detection
            this.audioAnalyser = this.audioContext.createAnalyser();
            this.audioAnalyser.fftSize = 2048;
            this.audioAnalyser.smoothingTimeConstant = 0.3;
            this.audioAnalyser.minDecibels = -90;
            this.audioAnalyser.maxDecibels = -10;
            
            // Connect audio source to analyser
            this.audioSource.connect(this.audioAnalyser);
            console.log('✅ Audio analyser connected');
            
            // Verify the audio pipeline is working
            const bufferLength = this.audioAnalyser.frequencyBinCount;
            const dataArray = new Uint8Array(bufferLength);
            this.audioAnalyser.getByteFrequencyData(dataArray);
            
            console.log('✅ Audio monitoring fully initialized and active');
            console.log(`🎤 Audio context state: ${this.audioContext.state}`);
            console.log(`🎤 Sample rate: ${this.audioContext.sampleRate}Hz`);
            console.log(`🎤 FFT size: ${this.audioAnalyser.fftSize}`);
            console.log(`🎤 Buffer length: ${bufferLength}`);
            
            // Update status indicator
            this.updateAudioStatusIndicator(true);
            
            // Show success message to user
            this.showMessage('🎤 Audio monitoring activated successfully', 'success');
            
            // Test audio system after a brief delay (silent during initial startup)
            setTimeout(() => {
                this.testAudioSystem(true); // Pass silent flag during startup
            }, 1000);
            
            // Start a periodic health check
            this.startAudioHealthCheck();
            
            // Initialize audio level display
            this.updateAudioLevelDisplay(0);
            
        } catch (error) {
            console.error('❌ Failed to complete audio setup:', error);
            
            // More graceful error handling - try recovery first
            if (error.message.includes('Audio context not ready') || error.message.includes('suspended')) {
                console.log('🔄 Audio context issue, scheduling recovery...');
                this.showMessage('🎤 Audio context suspended. Click anywhere to activate audio monitoring.', 'info');
                // Don't disable immediately - give user chance to interact
                return;
            }
            
            // Only disable after failed recovery attempts
            if (!this.audioSetupRetryCount) this.audioSetupRetryCount = 0;
            this.audioSetupRetryCount++;
            
            if (this.audioSetupRetryCount < 2) {
                console.log(`🔄 Audio setup retry ${this.audioSetupRetryCount}/2`);
                this.showMessage(`🔄 Audio setup retry ${this.audioSetupRetryCount}/2...`, 'info');
                setTimeout(() => {
                    this.completeAudioSetup();
                }, 2000);
            } else {
                console.log('❌ Audio setup failed after retries, disabling');
                this.settings.audioDetectionEnabled = false;
                this.updateAudioStatusIndicator(false);
                this.showMessage('⚠️ Audio setup failed after multiple attempts. Continuing without audio monitoring.', 'warning');
            }
        }
    }
    
    startAudioHealthCheck() {
        // Skip health checks if disabled
        if (this.settings.audioHealthCheckEnabled === false) {
            console.log('🔇 Audio health checks disabled by configuration');
            return;
        }
        
        // Clear any existing health check
        if (this.audioHealthCheckTimer) {
            clearInterval(this.audioHealthCheckTimer);
        }
        
        // Start health checks after a delay to allow system initialization
        setTimeout(() => {
            this.audioHealthCheckTimer = setInterval(() => {
                this.performDetailedHealthCheck();
            }, 30000); // Check every 30 seconds to reduce false positives
        }, 45000); // Wait 45 seconds before starting health checks
    }

    performDetailedHealthCheck() {
        console.log('🩺 === DETAILED AUDIO HEALTH CHECK ===');
        
        let healthIssues = [];
        let healthScore = 100;
        
        // 1. Check core components
        if (!this.audioContext) {
            healthIssues.push('Audio context missing');
            healthScore -= 40;
        } else if (this.audioContext.state !== 'running') {
            healthIssues.push(`Audio context ${this.audioContext.state}`);
            healthScore -= 30;
        }
        
        if (!this.audioAnalyser) {
            healthIssues.push('Audio analyser missing');
            healthScore -= 40;
        }
        
        if (!this.stream) {
            healthIssues.push('Media stream missing');
            healthScore -= 30;
        }
        
        // 2. Check audio tracks
        if (this.stream) {
            const audioTracks = this.stream.getAudioTracks();
            const activeTracks = audioTracks.filter(track => 
                track.readyState === 'live' && track.enabled
            );
            
            if (audioTracks.length === 0) {
                healthIssues.push('No audio tracks');
                healthScore -= 35;
            } else if (activeTracks.length === 0) {
                healthIssues.push('No active audio tracks');
                healthScore -= 25;
            }
            
            // Check for muted tracks (be lenient during startup)
            const mutedTracks = audioTracks.filter(track => track.muted);
            const timeSinceInitialization = Date.now() - this.initializationTime;
            const isStartupPeriod = timeSinceInitialization < 30000;
            
            if (mutedTracks.length > 0 && !isStartupPeriod) {
                healthIssues.push(`${mutedTracks.length} muted tracks`);
                healthScore -= 15;
            } else if (mutedTracks.length > 0 && isStartupPeriod) {
                console.log(`ℹ️ ${mutedTracks.length} muted tracks detected during startup - monitoring`);
            }
        }
        
        // 3. Test audio data retrieval
        let audioTestPassed = false;
        let currentAudioLevel = 0;
        
        if (this.audioAnalyser) {
            try {
                const bufferLength = this.audioAnalyser.frequencyBinCount;
                const dataArray = new Uint8Array(bufferLength);
                this.audioAnalyser.getByteFrequencyData(dataArray);
                
                const sum = dataArray.reduce((a, b) => a + b, 0);
                currentAudioLevel = sum / bufferLength / 255;
                audioTestPassed = true;
                
                // Check if we're getting reasonable data (be lenient during startup)
                const timeSinceInitialization = Date.now() - this.initializationTime;
                const isStartupPeriod = timeSinceInitialization < 30000;
                
                if (sum === 0 && !isStartupPeriod) {
                    healthIssues.push('No audio data (all zeros)');
                    healthScore -= 20;
                } else if (sum === 0 && isStartupPeriod) {
                    console.log('ℹ️ No audio data detected during startup - monitoring');
                }
                
            } catch (error) {
                healthIssues.push(`Audio data test failed: ${error.message}`);
                healthScore -= 30;
            }
        }
        
        // 4. Check connection health tracking
        if (this.connectionHealth) {
            const timeSinceActivity = Date.now() - this.connectionHealth.lastValidLevel;
            if (timeSinceActivity > 15000) { // 15 seconds
                healthIssues.push(`No audio activity for ${Math.round(timeSinceActivity/1000)}s`);
                healthScore -= 25;
            }
            
            if (this.connectionHealth.consecutiveZeros > 30) {
                healthIssues.push(`${this.connectionHealth.consecutiveZeros} consecutive zero readings`);
                healthScore -= 15;
            }
        }
        
        // 5. Check monitoring timers
        if (!this.audioMonitoringTimer) {
            healthIssues.push('Audio monitoring timer stopped');
            healthScore -= 20;
            
            // Restart monitoring if needed
            if (this.isActive && this.settings.audioDetectionEnabled) {
                console.log('🔧 Restarting audio monitoring timer...');
                this.startContinuousAudioMonitoring();
            }
        }
        
        // 6. Generate health report
        const healthStatus = this.getHealthStatus(healthScore);
        
        console.log(`🩺 Health Score: ${healthScore}/100 (${healthStatus})`);
        console.log(`🩺 Audio Level: ${currentAudioLevel.toFixed(4)}`);
        console.log(`🩺 Voice Warnings: ${this.voiceWarningCount}/${this.settings.voiceWarningThreshold}`);
        
        // Update status indicator with health information
        this.updateAudioStatusIndicator(this.settings.audioDetectionEnabled && audioTestPassed, healthStatus);
        
        if (healthIssues.length > 0) {
            console.warn('🚨 Health Issues:', healthIssues);
            
            // Skip user notifications during startup period (first 30 seconds)
            const timeSinceInitialization = Date.now() - this.initializationTime;
            const isStartupPeriod = timeSinceInitialization < 30000;
            
            // Show user notification for critical issues (only after startup period)
            if (healthScore < 50 && !isStartupPeriod) {
                this.showMessage(`⚠️ Audio system health: ${healthStatus}. Issues detected: ${healthIssues.slice(0, 2).join(', ')}`, 'warning');
            } else if (isStartupPeriod) {
                console.log('ℹ️ Health issues detected during startup period - suppressing user notification');
            }
            
            // Auto-recovery for critical issues (more conservative)
            if (healthScore < 20 && !this.connectionRecoveryScheduled && !isStartupPeriod) {
                console.log('🚨 Critical health issues detected, triggering auto-recovery...');
                this.scheduleConnectionRecovery();
            }
        } else {
            console.log('✅ All health checks passed');
        }
        
        console.log('🩺 === HEALTH CHECK COMPLETE ===');
        
        // Store health data for debugging
        this.lastHealthCheck = {
            timestamp: Date.now(),
            score: healthScore,
            status: healthStatus,
            issues: healthIssues,
            audioLevel: currentAudioLevel,
            audioTestPassed
        };
    }

    getHealthStatus(score) {
        if (score >= 90) return 'Excellent';
        if (score >= 70) return 'Good';
        if (score >= 50) return 'Fair';
        if (score >= 30) return 'Poor';
        return 'Critical';
    }
    
    getConnectionStatus() {
        // Return the current connection status based on health check
        if (this.lastHealthCheck) {
            return this.lastHealthCheck.status;
        }
        
        // Simple fallback based on basic checks
        if (!this.audioContext || this.audioContext.state !== 'running') {
            return 'Critical';
        }
        if (!this.audioAnalyser || !this.stream) {
            return 'Poor';
        }
        
        return 'Good';
    }
    
    updateAudioStatusIndicator(isActive, connectionStatus = null) {
        const audioDot = document.getElementById('audio-status-dot');
        if (audioDot) {
            if (!isActive) {
                audioDot.style.background = '#6c757d'; // Gray for inactive
                audioDot.title = 'Audio monitoring inactive';
            } else if (connectionStatus) {
                // Color-coded based on connection health
                switch (connectionStatus) {
                    case 'Excellent':
                        audioDot.style.background = '#28a745'; // Green
                        audioDot.title = 'Audio connection excellent';
                        break;
                    case 'Good':
                        audioDot.style.background = '#17a2b8'; // Blue
                        audioDot.title = 'Audio connection good';
                        break;
                    case 'Fair':
                        audioDot.style.background = '#ffc107'; // Yellow
                        audioDot.title = 'Audio connection fair';
                        break;
                    case 'Poor':
                        audioDot.style.background = '#fd7e14'; // Orange
                        audioDot.title = 'Audio connection poor';
                        break;
                    case 'Critical':
                        audioDot.style.background = '#dc3545'; // Red
                        audioDot.title = 'Audio connection critical';
                        break;
                    default:
                        audioDot.style.background = '#17a2b8'; // Default blue
                        audioDot.title = 'Audio monitoring active';
                }
                
                // Add pulsing animation for poor connections
                if (connectionStatus === 'Poor' || connectionStatus === 'Critical') {
                    audioDot.style.animation = 'pulse 2s infinite';
                } else {
                    audioDot.style.animation = 'none';
                }
            } else {
                audioDot.style.background = '#17a2b8'; // Default blue for active
                audioDot.title = 'Audio monitoring active';
            }
        }
        
        // Update any audio status text elements
        const audioStatusText = document.getElementById('audio-status-text');
        if (audioStatusText) {
            if (!isActive) {
                audioStatusText.textContent = 'Audio: Inactive';
                audioStatusText.className = 'audio-status inactive';
            } else {
                const status = connectionStatus || 'Active';
                audioStatusText.textContent = `Audio: ${status}`;
                audioStatusText.className = `audio-status ${status.toLowerCase()}`;
            }
        }
    }
    

    
    forceAudioTest() {
        console.log('🧪 FORCING AUDIO TEST - This should trigger a warning!');
        // Reset cooldown and force detection
        this.lastVoiceDetectionTime = 0;
        this.handleBackgroundVoiceViolation();
    }
    
    async forceAudioActivation() {
        console.log('🔧 FORCE AUDIO ACTIVATION - Manually attempting to activate audio monitoring...');
        
        try {
            // Check current state
            console.log(`🔧 Current audio context state: ${this.audioContext?.state || 'null'}`);
            console.log(`🔧 Audio detection enabled: ${this.settings.audioDetectionEnabled}`);
            console.log(`🔧 Has audio analyser: ${!!this.audioAnalyser}`);
            
            if (!this.audioContext) {
                console.log('🔧 No audio context found, reinitializing audio monitoring...');
                await this.initializeAudioMonitoring();
                return;
            }
            
            if (this.audioContext.state === 'suspended') {
                console.log('🔧 Audio context suspended, attempting resume...');
                await this.audioContext.resume();
                console.log(`🔧 Audio context resume result: ${this.audioContext.state}`);
                
                if (this.audioContext.state === 'running' && !this.audioAnalyser) {
                    console.log('🔧 Audio context running but no analyser, completing setup...');
                    this.completeAudioSetup();
                }
            }
            
            if (this.audioContext.state === 'running' && this.audioAnalyser) {
                console.log('✅ Audio monitoring is active');
                this.testAudioSystem();
            } else {
                console.log('❌ Failed to activate audio monitoring');
            }
            
        } catch (error) {
            console.error('❌ Force activation failed:', error);
        }
    }
    
    testAudioSystem(silent = false) {
        console.log('🧪 Testing audio system initialization and functionality...');
        
        if (!this.audioAnalyser) {
            console.error('❌ Audio analyser not available');
            if (!silent) {
                this.showAudioRecoveryOptions('Audio analyser not initialized');
            }
            return false;
        }
        
        if (!this.audioContext) {
            console.error('❌ Audio context not available');
            if (!silent) {
                this.showAudioRecoveryOptions('Audio context not created');
            }
            return false;
        }
        
        console.log(`🎤 Audio context state: ${this.audioContext.state}`);
        console.log(`🎤 Audio detection enabled: ${this.settings.audioDetectionEnabled}`);
        
        if (this.audioContext.state !== 'running') {
            console.error('❌ Audio context is not running');
            if (!silent) {
                this.showAudioRecoveryOptions('Audio context not running');
            } else {
                console.log('ℹ️ Audio context not running during startup - this is normal');
            }
            return false;
        }
        
        try {
            // Test audio data retrieval
            const bufferLength = this.audioAnalyser.frequencyBinCount;
            const dataArray = new Uint8Array(bufferLength);
            this.audioAnalyser.getByteFrequencyData(dataArray);
            
            let sum = 0;
            for (let i = 0; i < bufferLength; i++) {
                sum += dataArray[i];
            }
            const avgLevel = sum / bufferLength;
            const testNormalizedLevel = avgLevel / 255;
            
            console.log(`🧪 Audio test results:`);
            console.log(`   - Buffer length: ${bufferLength}`);
            console.log(`   - Raw average level: ${avgLevel.toFixed(2)}`);
            console.log(`   - Normalized level: ${testNormalizedLevel.toFixed(4)}`);
            console.log(`   - Voice warning count: ${this.voiceWarningCount}/10`);
            console.log(`   - Audio tracks: ${this.stream?.getAudioTracks().length || 0}`);
            
            // Enhanced audio level checking with recovery suggestions
            if (avgLevel === 0) {
                console.warn('⚠️ No audio data detected - microphone might be muted or not working');
                if (!silent) {
                    this.showAudioTroubleshootingGuide();
                }
            } else if (avgLevel < 5) {
                // This is not a violation threshold, just a low audio level warning
                console.warn('⚠️ Very low audio levels detected');
                if (!silent) {
                    this.showMessage('🔊 Audio levels are very low. Please speak louder or check microphone volume.', 'warning');
                }
            } else {
                console.log('✅ Audio system is receiving data');
                if (!silent) {
                    this.showMessage('✅ Audio monitoring is active and detecting input', 'success');
                }
                

            }
            
            // Test the voice detection algorithm
            if (this.detectBackgroundVoice(testNormalizedLevel)) {
                console.log('🧪 Voice detection algorithm triggered during test');
            }
            
            return true;
            
        } catch (error) {
            console.error('❌ Audio system test failed:', error);
            if (!silent) {
                this.showAudioRecoveryOptions(`Test failed: ${error.message}`);
            }
            return false;
        }
    }



    showAudioTroubleshootingGuide() {
        const troubleshootingMessage = `
            <div style="background: #fff3cd; border: 1px solid #ffeaa7; border-radius: 8px; padding: 15px; margin: 10px 0;">
                <div style="font-weight: bold; color: #856404; margin-bottom: 10px;">🔧 Audio Troubleshooting Guide</div>
                <div style="color: #856404; line-height: 1.5;">
                    <strong>No audio detected. Please check:</strong><br>
                    • Microphone is connected and not muted<br>
                    • Browser has microphone permissions<br>
                    • No other application is using the microphone<br>
                    • System microphone volume is above 50%<br>
                    <br>
                    <button onclick="location.reload()" style="background: #28a745; color: white; border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer; margin-right: 10px;">🔄 Refresh Page</button>
                    <button onclick="window.open('/audio_diagnostic.html', '_blank')" style="background: #007bff; color: white; border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer;">🔍 Audio Diagnostic</button>
                </div>
            </div>
        `;
        
        this.showMessage(troubleshootingMessage, 'warning', true); // true for HTML content
    }

    showAudioRecoveryOptions(reason) {
        console.log(`🔧 Showing audio recovery options. Reason: ${reason}`);
        
        const recoveryMessage = `
            <div style="background: #f8d7da; border: 1px solid #f5c6cb; border-radius: 8px; padding: 15px; margin: 10px 0;">
                <div style="font-weight: bold; color: #721c24; margin-bottom: 10px;">⚠️ Audio System Issue</div>
                <div style="color: #721c24; line-height: 1.5;">
                    <strong>Issue:</strong> ${reason}<br>
                    <strong>Recovery Options:</strong><br>
                    <br>
                    <button onclick="location.reload()" style="background: #dc3545; color: white; border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer; margin-right: 10px;">🔧 Reload Page</button>
                    <button onclick="interviewProctoring.continueWithoutAudio()" style="background: #6c757d; color: white; border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer; margin-right: 10px;">▶️ Continue Without Audio</button>
                    <button onclick="location.reload()" style="background: #007bff; color: white; border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer;">🔄 Refresh Page</button>
                </div>
            </div>
        `;
        
        this.showMessage(recoveryMessage, 'error', true);
    }



    scheduleAudioRetryInitialization() {
        if (this.audioRetryScheduled) {
            return; // Prevent multiple retries
        }
        
        this.audioRetryScheduled = true;
        
        setTimeout(async () => {
            try {
                console.log('🔄 Retrying audio initialization...');
                await this.initializeAudioMonitoring();
                this.audioRetryScheduled = false;
            } catch (error) {
                console.error('🔄 Audio retry failed:', error);
                this.audioRetryScheduled = false;
                // Let the original error handling in initializeAudioMonitoring deal with this
            }
        }, 3000); // Wait 3 seconds before retry
    }

    continueWithoutAudio() {
        console.log('▶️ Continuing interview without audio monitoring');
        this.settings.audioDetectionEnabled = false;
        this.updateAudioStatusIndicator(false);
        this.showMessage('▶️ Interview continuing with video monitoring only. Audio detection disabled.', 'info');
    }
    

    
    updateSettingsFromServer(serverSettings) {
        console.log('📡 Updating settings from server:', serverSettings);
        console.log('🔍 BEFORE UPDATE - Current voiceWarningThreshold:', this.settings.voiceWarningThreshold);
        
        // Update audio monitoring settings
        if (serverSettings.audio_monitoring_enabled !== undefined) {
            this.settings.audioDetectionEnabled = serverSettings.audio_monitoring_enabled;
        }
        
        if (serverSettings.max_audio_warnings_before_termination !== undefined) {
            console.log('🔄 UPDATING voiceWarningThreshold from', this.settings.voiceWarningThreshold, 'to', serverSettings.max_audio_warnings_before_termination);
            this.settings.voiceWarningThreshold = serverSettings.max_audio_warnings_before_termination;
            console.log('🟢 [DEBUG] voiceWarningThreshold after update:', this.settings.voiceWarningThreshold);
        }
        
        if (serverSettings.audio_detection_sensitivity !== undefined) {
            this.voiceDetectionSensitivity = serverSettings.audio_detection_sensitivity;
        }
        
        // Update other settings as needed
        if (serverSettings.max_violations_before_termination !== undefined) {
            this.settings.warningThreshold = serverSettings.max_violations_before_termination;
        }
        
        console.log('✅ Settings updated:', {
            audioEnabled: this.settings.audioDetectionEnabled,
            voiceWarningThreshold: this.settings.voiceWarningThreshold,
            voiceDetectionSensitivity: this.voiceDetectionSensitivity
        });
        console.log('🔍 AFTER UPDATE - Final voiceWarningThreshold:', this.settings.voiceWarningThreshold);
        
        // Update UI counters to reflect new thresholds
        this.refreshViolationCounterUI();
    }
    
    refreshViolationCounterUI() {
        // UI elements removed - method kept for compatibility
        console.log(`🔄 UI updated: Audio violations ${this.voiceWarningCount}/${this.settings.voiceWarningThreshold}`);
    }
    
    async setupBaseline() {
        console.log('Setting up baseline face recognition...');
        
        try {
            // Show instruction to user
            this.showMessage('Please look directly at the camera for baseline setup...', 'info');
            
            // Wait a moment for user to position
            await new Promise(resolve => setTimeout(resolve, 3000));
            
            // Capture frame
            const frameData = this.captureFrame();
            
            // Validate frame data before sending
            if (!frameData) {
                throw new Error('Failed to capture baseline frame. Please ensure camera is working.');
            }
            
            // Send to server
            const response = await fetch(`/api/proctoring/baseline/${this.sessionId}/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    frame_data: frameData
                })
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.baselineSetup = true;
                this.showMessage('Baseline setup complete. Monitoring started.', 'success');
                console.log('Baseline setup completed');
            } else {
                throw new Error(data.error);
            }
            
        } catch (error) {
            console.error('Baseline setup failed:', error);
            this.showMessage('Baseline setup failed. Continuing with basic monitoring.', 'warning');
        }
    }
    
    captureFrame() {
        try {
            // Enhanced validation with detailed logging
            if (!this.videoElement) {
                console.error('❌ Video element is null');
                return null;
            }
            
            if (this.videoElement.readyState < 2) {
                console.warn(`⚠️ Video not ready for capture (readyState: ${this.videoElement.readyState})`);
                return null;
            }
            
            if (!this.videoElement.videoWidth || !this.videoElement.videoHeight) {
                console.error(`❌ Video dimensions invalid: ${this.videoElement.videoWidth}x${this.videoElement.videoHeight}`);
                return null;
            }
            
            if (!this.canvasElement) {
                console.error('❌ Canvas element not available');
                return null;
            }
            
            // Log video status periodically
            if (!this.lastFrameCaptureLog || Date.now() - this.lastFrameCaptureLog > 10000) {
                console.log(`📹 Video status: ${this.videoElement.videoWidth}x${this.videoElement.videoHeight}, readyState: ${this.videoElement.readyState}`);
                this.lastFrameCaptureLog = Date.now();
            }
            
            // Set canvas dimensions
            this.canvasElement.width = this.videoElement.videoWidth;
            this.canvasElement.height = this.videoElement.videoHeight;
            
            // Get context and draw frame
            const context = this.canvasElement.getContext('2d');
            if (!context) {
                console.error('❌ Failed to get canvas 2D context');
                return null;
            }
            
            context.drawImage(this.videoElement, 0, 0);
            
            // Convert to base64
            const dataURL = this.canvasElement.toDataURL('image/jpeg', 0.8);
            
            // Validate result
            if (!dataURL || !dataURL.startsWith('data:image/')) {
                console.error('❌ Failed to capture valid frame data');
                return null;
            }
            
            // Check data size (should be reasonable for a JPEG)
            if (dataURL.length < 1000) {
                console.error('❌ Captured frame data too small, likely invalid');
                return null;
            }
            
            // Success - log occasionally
            if (!this.lastSuccessfulCapture || Date.now() - this.lastSuccessfulCapture > 30000) {
                console.log(`✅ Frame captured successfully (${Math.round(dataURL.length / 1024)}KB)`);
                this.lastSuccessfulCapture = Date.now();
            }
            
            return dataURL;
            
        } catch (error) {
            console.error('❌ Error capturing frame:', error);
            console.error('❌ Stack trace:', error.stack);
            return null;
        }
    }
    
    startMonitoring() {
        console.log('Starting real-time monitoring...');
        
        // Start video monitoring
        this.detectionTimer = setInterval(async () => {
            if (!this.isActive) return;
            
            try {
                await this.processFrame();
            } catch (error) {
                console.error('Error processing frame:', error);
            }
        }, this.settings.detectionInterval);
        
        // Audio monitoring is already started in initializeAudioMonitoring()
        console.log('🎤 Audio monitoring already active via startContinuousAudioMonitoring()');
    }
    
    // startBackgroundVoiceDetection removed - now using startContinuousAudioMonitoring()

    monitorStreamHealth() {
        // Skip stream health monitoring if disabled
        if (this.settings.audioStreamHealthMonitoring === false) {
            return;
        }
        
        if (!this.stream) {
            console.warn('🚨 Stream health check: No stream available');
            return;
        }
        
        const audioTracks = this.stream.getAudioTracks();
        if (audioTracks.length === 0) {
            console.warn('🚨 Stream health check: No audio tracks in stream');
            this.scheduleConnectionRecovery();
            return;
        }
        
        let healthyTracks = 0;
        let issues = [];
        
        audioTracks.forEach((track, index) => {
            const trackHealth = {
                enabled: track.enabled,
                muted: track.muted,
                readyState: track.readyState,
                label: track.label || `Track ${index}`
            };
            
            if (track.readyState === 'ended') {
                issues.push(`Track ${index} ended`);
            } else if (!track.enabled) {
                issues.push(`Track ${index} disabled`);
            } else if (track.muted) {
                issues.push(`Track ${index} muted`);
            } else {
                healthyTracks++;
            }
            
            // Log detailed track info periodically
            if (Date.now() % 30000 < 5000) { // Every 30 seconds
                console.log(`🎤 Track ${index} health:`, trackHealth);
            }
        });
        
        // Check startup grace period before showing critical warnings
        const timeSinceInitialization = Date.now() - this.initializationTime;
        const isStartupPeriod = timeSinceInitialization < 30000;
        
        if (healthyTracks === 0) {
            console.error('🚨 Stream health critical: No healthy audio tracks');
            
            // Only show user notification and trigger recovery after startup period
            if (!isStartupPeriod) {
                this.showMessage('🚨 Audio stream health critical. Attempting recovery...', 'error');
                this.scheduleConnectionRecovery();
            } else {
                console.log('ℹ️ Stream health issues during startup period - monitoring without user notification');
            }
        } else if (issues.length > 0) {
            console.warn('🟡 Stream health issues:', issues);
        }
    }

    monitorConnectionStability() {
        if (!this.audioContext || !this.audioAnalyser) {
            return;
        }
        
        try {
            // Quick stability test
            const bufferLength = this.audioAnalyser.frequencyBinCount;
            const dataArray = new Uint8Array(bufferLength);
            this.audioAnalyser.getByteFrequencyData(dataArray);
            
            // Check for data corruption or invalid values
            let corruptedSamples = 0;
            let validSamples = 0;
            
            for (let i = 0; i < Math.min(bufferLength, 100); i++) { // Sample first 100 values
                if (isNaN(dataArray[i]) || !isFinite(dataArray[i])) {
                    corruptedSamples++;
                } else {
                    validSamples++;
                }
            }
            
            const corruptionRatio = corruptedSamples / (corruptedSamples + validSamples);
            
            if (corruptionRatio > 0.1) { // More than 10% corrupted
                console.warn(`🚨 Connection stability issue: ${(corruptionRatio * 100).toFixed(1)}% corrupted samples`);
                this.scheduleConnectionRecovery();
            }
            
            // Track stability metrics
            if (!this.stabilityMetrics) {
                this.stabilityMetrics = {
                    checks: 0,
                    successfulChecks: 0,
                    lastSuccessfulCheck: Date.now()
                };
            }
            
            this.stabilityMetrics.checks++;
            if (corruptionRatio <= 0.1) {
                this.stabilityMetrics.successfulChecks++;
                this.stabilityMetrics.lastSuccessfulCheck = Date.now();
            }
            
            // Calculate stability percentage
            const stabilityPercentage = (this.stabilityMetrics.successfulChecks / this.stabilityMetrics.checks) * 100;
            
            // Log stability info periodically
            if (this.stabilityMetrics.checks % 20 === 0) { // Every 60 seconds
                console.log(`🔍 Connection stability: ${stabilityPercentage.toFixed(1)}% (${this.stabilityMetrics.successfulChecks}/${this.stabilityMetrics.checks})`);
                
                if (stabilityPercentage < 70) {
                    console.warn('🟡 Connection stability below 70%');
                    this.showMessage(`⚠️ Audio connection stability: ${stabilityPercentage.toFixed(0)}%`, 'warning');
                }
            }
            
        } catch (error) {
            console.error('🚨 Connection stability check failed:', error);
            this.handleAudioAnalysisError(error);
        }
    }

    // Enhanced cleanup to stop all monitoring timers
    cleanup() {
        console.log('🧹 Cleaning up audio monitoring...');
        
        // Stop all monitoring timers
        if (this.audioMonitoringTimer) {
            clearInterval(this.audioMonitoringTimer);
            this.audioMonitoringTimer = null;
        }
        
        if (this.audioHealthCheckTimer) {
            clearInterval(this.audioHealthCheckTimer);
            this.audioHealthCheckTimer = null;
        }
        
        if (this.streamHealthTimer) {
            clearInterval(this.streamHealthTimer);
            this.streamHealthTimer = null;
        }
        
        if (this.connectionStabilityTimer) {
            clearInterval(this.connectionStabilityTimer);
            this.connectionStabilityTimer = null;
        }
        
        // Reset connection state
        this.connectionRecoveryScheduled = false;
        this.connectionHealth = null;
        this.stabilityMetrics = null;
        this.audioAnalysisErrors = 0;
        
        console.log('✅ Audio monitoring cleanup complete');
    }
    
    analyzeAudioForBackgroundVoices() {
        // Comprehensive connection validation before analysis
        if (!this.validateAudioConnection()) {
            return;
        }

        try {
            const bufferLength = this.audioAnalyser.frequencyBinCount;
            const dataArray = new Uint8Array(bufferLength);
            this.audioAnalyser.getByteFrequencyData(dataArray);
            
            // Calculate audio level with error checking
            let sum = 0;
            let validSamples = 0;
            for (let i = 0; i < bufferLength; i++) {
                if (!isNaN(dataArray[i]) && isFinite(dataArray[i])) {
                    sum += dataArray[i];
                    validSamples++;
                }
            }
            
            if (validSamples === 0) {
                console.warn('🎤 No valid audio samples received - connection may be lost');
                this.scheduleConnectionRecovery();
                return;
            }
            
            const avgLevel = sum / validSamples;
            const normalizedLevel = avgLevel / 255;
            
        // Enhanced connection health tracking
        this.updateConnectionHealth(normalizedLevel);
        
        // Update status indicator with current health
        const connectionStatus = this.getConnectionStatus();
        this.updateAudioStatusIndicator(true, connectionStatus);
        
        // Debug audio levels every 3 seconds with connection status
        if (!this.lastAudioLogTime || Date.now() - this.lastAudioLogTime > 3000) {
            console.log(`🎤 Audio Level: ${normalizedLevel.toFixed(4)} | Connection: ${connectionStatus} | Detection: ${this.settings.audioDetectionEnabled}`);
            this.lastAudioLogTime = Date.now();
        }
        
        // Update the audio status display with current level
        this.updateAudioLevelDisplay(normalizedLevel);            // Pass the level to detection (don't store here - detectBackgroundVoice will handle storage)
            if (this.detectBackgroundVoice(normalizedLevel)) {
                console.log(`🚨 AUDIO VIOLATION TRIGGERED! Level: ${normalizedLevel.toFixed(4)}`);
                this.handleBackgroundVoiceViolation();
            }
            
        } catch (error) {
            console.error('🚨 Audio analysis failed:', error);
            this.handleAudioAnalysisError(error);
        }
    }

    validateAudioConnection() {
        // Skip validation during initial startup period (first 15 seconds)
        const timeSinceInitialization = Date.now() - this.initializationTime;
        if (timeSinceInitialization < 15000) {
            console.log('ℹ️ Skipping audio validation during startup period');
            return true;
        }
        
        let issuesSeverity = 'none';
        
        // Step 1: Check if audio analyser exists and is valid
        if (!this.audioAnalyser) {
            console.warn('🎤 No audio analyser available');
            this.scheduleConnectionRecovery('major');
            return false;
        }
        
        // Step 2: Check audio context state
        if (!this.audioContext) {
            console.warn('🎤 No audio context available');
            this.scheduleConnectionRecovery('critical');
            return false;
        }
        
        if (this.audioContext.state === 'suspended') {
            console.warn('🎤 Audio context suspended');
            // Don't schedule recovery for suspended context - user needs to interact
            return false;
        }
        
        if (this.audioContext.state !== 'running') {
            console.warn(`🎤 Audio context not running: ${this.audioContext.state}`);
            this.scheduleConnectionRecovery('major');
            return false;
        }
        
        // Step 3: Check media stream
        if (!this.stream) {
            console.warn('🎤 No media stream available');
            this.scheduleConnectionRecovery('critical');
            return false;
        }
        
        // Step 4: Check audio tracks
        const audioTracks = this.stream.getAudioTracks();
        if (audioTracks.length === 0) {
            console.warn('🎤 No audio tracks in stream');
            this.scheduleConnectionRecovery('major');
            return false;
        }
        
        // Step 5: Check if audio tracks are active
        const activeTracks = audioTracks.filter(track => 
            track.readyState === 'live' && track.enabled
        );
        
        if (activeTracks.length === 0) {
            console.warn('🎤 No active audio tracks found');
            this.scheduleConnectionRecovery('major');
            return false;
        }
        
        // Step 6: Check for muted tracks (minor issue - less aggressive)
        const mutedTracks = audioTracks.filter(track => track.muted);
        if (mutedTracks.length > 0 && mutedTracks.length === audioTracks.length) {
            // Only log warning if not configured to suppress
            if (!this.settings.suppressAudioWarnings) {
                console.warn('🎤 All audio tracks are muted - may affect voice detection');
            }
            
            // Try recovery if enabled
            if (this.settings.audioTrackRecovery) {
                this.attemptAudioTrackRecovery();
            }
            
            // Don't fail validation for muted tracks if we have recovery enabled
            if (!this.settings.audioTrackRecovery) {
                this.scheduleConnectionRecovery('minor');
                return false;
            }
        }
        
        return true;
    }

    updateConnectionHealth(audioLevel) {
        if (!this.connectionHealth) {
            this.connectionHealth = {
                lastValidLevel: Date.now(),
                consecutiveZeros: 0,
                healthScore: 100,
                recoveryAttempts: 0,
                lastHealthWarning: 0
            };
        }
        
        // Track audio activity with more lenient threshold
        const isValidActivity = audioLevel > 0.0001; // Very low threshold, but not zero
        const hasAnySignal = audioLevel > 0; // Any signal at all, even noise
        
        if (isValidActivity) {
            this.connectionHealth.lastValidLevel = Date.now();
            this.connectionHealth.consecutiveZeros = 0;
            this.connectionHealth.healthScore = Math.min(100, this.connectionHealth.healthScore + 1);
        } else if (hasAnySignal) {
            // Even very low levels count as some activity
            this.connectionHealth.lastValidLevel = Date.now();
            this.connectionHealth.consecutiveZeros = 0;
        } else {
            this.connectionHealth.consecutiveZeros++;
            
            // Be more lenient - only decrease health after sustained silence
            if (this.connectionHealth.consecutiveZeros > 60) { // 30 seconds of absolute zeros
                this.connectionHealth.healthScore = Math.max(0, this.connectionHealth.healthScore - 1);
            }
        }
        
        // Check for connection loss - be more conservative
        const timeSinceLastActivity = Date.now() - this.connectionHealth.lastValidLevel;
        const timeSinceLastWarning = Date.now() - this.connectionHealth.lastHealthWarning;
        
        // Only warn about connection loss if:
        // 1. More than 60 seconds of no activity
        // 2. Haven't warned in the last 5 minutes
        // 3. Health score is critically low
        if (timeSinceLastActivity > 60000 && 
            timeSinceLastWarning > 300000 && 
            this.connectionHealth.healthScore < 20) {
            
            console.warn('🚨 Audio connection may be lost - no activity for 60+ seconds');
            this.connectionHealth.lastHealthWarning = Date.now();
            this.scheduleConnectionRecovery('major');
        }
    }

    getConnectionStatus() {
        if (!this.connectionHealth) return 'Unknown';
        
        if (this.connectionHealth.healthScore > 80) return 'Excellent';
        if (this.connectionHealth.healthScore > 60) return 'Good';
        if (this.connectionHealth.healthScore > 40) return 'Fair';
        if (this.connectionHealth.healthScore > 20) return 'Poor';
        return 'Critical';
    }

    scheduleConnectionRecovery(severity = 'minor') {
        // Skip auto-recovery if disabled
        if (this.settings.autoRecoveryEnabled === false) {
            // Only log this message once every 5 minutes to reduce console noise
            if (!this.lastAutoRecoveryMessage || (Date.now() - this.lastAutoRecoveryMessage) > 300000) {
                console.log('🔇 Auto-recovery disabled by configuration');
                this.lastAutoRecoveryMessage = Date.now();
            }
            return;
        }
        
        // Prevent multiple recovery attempts
        if (this.connectionRecoveryScheduled) {
            return;
        }
        
        // Don't trigger recovery for minor issues too quickly
        if (!this.lastRecoveryTime) this.lastRecoveryTime = 0;
        const timeSinceLastRecovery = Date.now() - this.lastRecoveryTime;
        
        if (severity === 'minor' && timeSinceLastRecovery < 30000) { // 30 seconds cooldown for minor issues
            console.log('🔄 Recovery cooldown active, skipping minor issue');
            return;
        }
        
        this.connectionRecoveryScheduled = true;
        this.lastRecoveryTime = Date.now();
        
        // Show user notification only for significant issues
        if (severity === 'critical') {
            this.showMessage('🔧 Critical audio connection issue detected. Attempting recovery...', 'error');
        } else if (severity === 'major') {
            this.showMessage('🔧 Audio connection issue detected. Attempting recovery...', 'warning');
        } else {
            // For minor issues, only log, don't show popup
            console.log('🔧 Minor audio connection issue detected, attempting quiet recovery...');
        }
        
        // Schedule recovery after a short delay
        setTimeout(() => {
            this.attemptConnectionRecovery(severity);
        }, severity === 'critical' ? 1000 : 3000);
    }

    async attemptConnectionRecovery(severity = 'major') {
        console.log(`🔧 Attempting audio connection recovery (${severity})...`);
        
        if (!this.connectionHealth) {
            this.connectionHealth = { recoveryAttempts: 0 };
        }
        
        this.connectionHealth.recoveryAttempts++;
        
        try {
            let recoveryNeeded = false;
            
            // Step 1: Try to resume audio context if suspended
            if (this.audioContext && this.audioContext.state === 'suspended') {
                console.log('🔧 Resuming suspended audio context...');
                try {
                    await this.audioContext.resume();
                    recoveryNeeded = true;
                } catch (error) {
                    console.log('🔧 Audio context resume failed, user interaction needed');
                    // Don't treat this as a failure - just needs user interaction
                    this.connectionRecoveryScheduled = false;
                    return;
                }
            }
            
            // Step 2: Check if stream is still valid
            if (this.stream) {
                const audioTracks = this.stream.getAudioTracks();
                const deadTracks = audioTracks.filter(track => track.readyState === 'ended');
                
                if (deadTracks.length > 0) {
                    console.log('🔧 Detected dead audio tracks, reinitializing audio...');
                    await this.initializeAudioMonitoring();
                    recoveryNeeded = true;
                }
            }
            
            // Step 3: Recreate audio pipeline if needed
            if (!this.audioAnalyser || !this.audioSource) {
                console.log('🔧 Recreating audio analysis pipeline...');
                await this.initializeAudioMonitoring();
                recoveryNeeded = true;
            }
            
            // Step 4: Test the recovered connection (only if recovery was actually performed)
            if (recoveryNeeded) {
                const isWorking = await this.testRecoveredConnection();
                
                if (isWorking) {
                    console.log('✅ Audio connection recovery successful');
                    // Only show success message for major/critical issues
                    if (severity !== 'minor') {
                        this.showMessage('✅ Audio connection restored', 'success');
                    }
                    this.connectionHealth.healthScore = 80; // Reset to good health
                    this.connectionHealth.recoveryAttempts = 0; // Reset counter on success
                } else {
                    throw new Error('Recovery test failed');
                }
            } else {
                console.log('🔧 No recovery actions needed, connection appears stable');
                this.connectionHealth.healthScore = Math.min(100, this.connectionHealth.healthScore + 10);
            }
            
        } catch (error) {
            console.error('❌ Audio connection recovery failed:', error);
            
            if (severity === 'critical' || this.connectionHealth.recoveryAttempts >= 3) {
                console.log('❌ Max recovery attempts reached or critical failure, disabling audio monitoring');
                this.showMessage('❌ Audio monitoring disabled due to persistent connection issues. Interview continues with video only.', 'error');
                this.settings.audioDetectionEnabled = false;
                this.updateAudioStatusIndicator(false);
            } else {
                console.log(`🔄 Recovery attempt ${this.connectionHealth.recoveryAttempts}/3 failed, will retry later`);
                // Don't schedule immediate retry for minor issues
                if (severity !== 'minor') {
                    setTimeout(() => {
                        this.connectionRecoveryScheduled = false;
                        this.scheduleConnectionRecovery(severity);
                    }, 10000); // Wait 10 seconds before retry
                }
            }
        } finally {
            this.connectionRecoveryScheduled = false;
        }
    }

    async attemptAudioTrackRecovery(trackIndex = null) {
        console.log('🔧 Attempting audio track recovery...');
        
        try {
            if (!this.stream) {
                console.log('❌ No media stream available for recovery');
                return false;
            }
            
            const audioTracks = this.stream.getAudioTracks();
            
            if (audioTracks.length === 0) {
                console.log('❌ No audio tracks available for recovery');
                return false;
            }
            
            let recoveredTracks = 0;
            
            // If specific track index provided, only recover that track
            const tracksToRecover = trackIndex !== null ? [audioTracks[trackIndex]] : audioTracks;
            
            for (let i = 0; i < tracksToRecover.length; i++) {
                const track = tracksToRecover[i];
                if (!track) continue;
                
                const originalIndex = trackIndex !== null ? trackIndex : i;
                
                // Enable track if disabled
                if (!track.enabled) {
                    track.enabled = true;
                    console.log(`✅ Re-enabled audio track ${originalIndex}`);
                    recoveredTracks++;
                }
                
                // Check if track is live
                if (track.readyState !== 'live') {
                    console.log(`⚠️ Audio track ${originalIndex} is not live (${track.readyState})`);
                    continue;
                }
                
                // For muted tracks, we can't directly unmute them, but we can restart the stream
                if (track.muted && recoveredTracks === 0) {
                    console.log(`🔄 Track ${originalIndex} is muted, may need stream restart`);
                    // We'll handle this in the connection recovery mechanism
                }
            }
            
            console.log(`✅ Audio track recovery complete: ${recoveredTracks} tracks recovered`);
            return recoveredTracks > 0;
            
        } catch (error) {
            console.error('❌ Audio track recovery failed:', error);
            return false;
        }
    }

    async testRecoveredConnection() {
        try {
            if (!this.audioAnalyser) return false;
            
            // Wait a moment for the pipeline to stabilize
            await new Promise(resolve => setTimeout(resolve, 500));
            
            // Try to get audio data
            const bufferLength = this.audioAnalyser.frequencyBinCount;
            const dataArray = new Uint8Array(bufferLength);
            this.audioAnalyser.getByteFrequencyData(dataArray);
            
            // Check if we're getting valid data
            const hasValidData = dataArray.some(value => value > 0);
            
            console.log(`🧪 Recovery test: ${hasValidData ? 'PASSED' : 'FAILED'} - got ${hasValidData ? 'valid' : 'no'} audio data`);
            
            return hasValidData;
            
        } catch (error) {
            console.error('❌ Recovery test failed:', error);
            return false;
        }
    }

    handleAudioAnalysisError(error) {
        console.error('🚨 Audio analysis error details:', error);
        
        // Count consecutive errors
        if (!this.audioAnalysisErrors) {
            this.audioAnalysisErrors = 0;
        }
        this.audioAnalysisErrors++;
        
        // If too many errors, trigger recovery
    if (this.audioAnalysisErrors > 5) { // Not a violation threshold, just error recovery
            console.warn('🚨 Too many audio analysis errors, triggering recovery...');
            this.audioAnalysisErrors = 0; // Reset counter
            this.scheduleConnectionRecovery();
        }
    }
    
    detectBackgroundVoice(currentLevel) {
        // EXTREMELY RESTRICTIVE background voice detection - only for clear secondary human voices
        const candidateVoiceThreshold = 0.2; // Much higher threshold for normal speaking
        const backgroundVoiceThreshold = 0.15; // Much higher threshold for background
        const cooldownPeriod = 30000; // Increased to 30 seconds between detections
        
        // Log current level every few checks (less spam)
        if (!this.audioLogCounter) this.audioLogCounter = 0;
        this.audioLogCounter++;
        
        if (this.audioLogCounter % 20 === 0) { // Log every 20th check (every 10 seconds)
            console.log(`🎤 Audio monitoring: ${currentLevel.toFixed(4)} | Background violations: ${this.voiceWarningCount}/10`);
        }
        
        // Store audio levels for pattern analysis
        this.lastAudioLevels.push(currentLevel);
        if (this.lastAudioLevels.length > 20) {
            this.lastAudioLevels.shift();
        }
        
        // Need sufficient samples for analysis
        if (this.lastAudioLevels.length < 15) {
            return false;
        }
        
        // FIRST CHECK: Must be significant audio level
        if (currentLevel < 0.1 || this.lastAudioLevels.slice(-10).every(level => level < 0.08)) {
            return false; // Too quiet to be human speech
        }
        
        // Analyze for background voice patterns
        const isBackgroundVoice = this.analyzeForBackgroundVoicePatterns(currentLevel);
        
        if (isBackgroundVoice) {
            // ADDITIONAL VALIDATION: Check if this really looks like secondary human voice
            const recentHighLevels = this.lastAudioLevels.slice(-15).filter(level => level > 0.12);
            const avgHighLevel = recentHighLevels.reduce((a, b) => a + b, 0) / recentHighLevels.length;
            
            // Must have sustained significant audio activity to be human speech
            if (recentHighLevels.length < 10 || avgHighLevel < 0.18) {
                if (this.audioLogCounter % 40 === 0) {
                    console.log(`🔍 Pattern detected but insufficient for human speech validation`);
                }
                return false;
            }
            
            // Check cooldown
            const now = Date.now();
            if (!this.lastVoiceDetectionTime || now - this.lastVoiceDetectionTime > cooldownPeriod) {
                console.log(`🚨 SECONDARY HUMAN VOICE DETECTED - Strong evidence of multiple speakers`);
                console.log(`📊 Audio stats: recent high levels: ${recentHighLevels.length}/15, avg: ${avgHighLevel.toFixed(3)}`);
                this.lastVoiceDetectionTime = now;
                return true;
            } else {
                const remainingCooldown = Math.ceil((cooldownPeriod - (now - this.lastVoiceDetectionTime)) / 1000);
                if (this.audioLogCounter % 20 === 0) {
                    console.log(`⏱️ Secondary voice detected but in cooldown (${remainingCooldown}s remaining)`);
                }
            }
        }
        
        return false;
    }
    
    calculateVariance(values) {
        const avg = values.reduce((a, b) => a + b, 0) / values.length;
        const squaredDiffs = values.map(val => Math.pow(val - avg, 2));
        return squaredDiffs.reduce((a, b) => a + b, 0) / values.length;
    }
    
    analyzeForBackgroundVoicePatterns(currentLevel) {
        // HIGHLY RESTRICTIVE pattern analysis - only detect clear secondary human voices
        const recent = this.lastAudioLevels.slice(-15); // Use more samples for better analysis
        if (recent.length < 15) return false; // Need sufficient data
        
        const avgLevel = recent.reduce((a, b) => a + b, 0) / recent.length;
        const maxLevel = Math.max(...recent);
        const minLevel = Math.min(...recent);
        
        // MUST BE SIGNIFICANT AUDIO FIRST - ignore very low levels
        if (avgLevel < 0.12 || maxLevel < 0.2) {
            return false; // Too quiet to be human speech
        }
        
        // Pattern 1: CONVERSATION-LIKE rhythm (voices taking turns)
        const levelChanges = [];
        const significantChanges = [];
        for (let i = 1; i < recent.length; i++) {
            const change = Math.abs(recent[i] - recent[i-1]);
            levelChanges.push(change);
            if (change > 0.05) significantChanges.push(change); // Only count significant changes
        }
        const avgLevelChange = levelChanges.reduce((a, b) => a + b, 0) / levelChanges.length;
        const hasConversationPattern = significantChanges.length >= 5 && avgLevelChange > 0.03;
        
        // Pattern 2: OVERLAPPING SPEECH (multiple people talking simultaneously)
        const variance = this.calculateVariance(recent);
        const isHighlyVariable = variance > 0.015 && avgLevel > 0.15; // Very high thresholds
        
        // Pattern 3: DISTINCT VOICE PEAKS (different speakers)
        const voicePeaks = recent.filter((level, i) => {
            if (i < 2 || i >= recent.length - 2) return false;
            // Must be a clear peak with significant amplitude
            return level > recent[i-1] && level > recent[i+1] && 
                   level > recent[i-2] && level > recent[i+2] && 
                   level > 0.15; // Much higher threshold
        });
        const hasMultipleVoicePeaks = voicePeaks.length >= 4; // Need multiple distinct peaks
        
        // Pattern 4: FREQUENCY DISTRIBUTION (human speech has specific patterns)
        const lowActivity = recent.filter(l => l > 0.05 && l < 0.1).length;
        const midActivity = recent.filter(l => l >= 0.1 && l < 0.2).length;
        const highActivity = recent.filter(l => l >= 0.2).length;
        const hasHumanSpeechDistribution = midActivity >= 3 && highActivity >= 2;
        
        // EXCLUDE SINGLE SPEAKER (candidate talking normally)
        const dynamicRange = maxLevel - minLevel;
        const isSingleSpeakerPattern = (
            dynamicRange > 0.1 && // Good dynamic range for single speaker
            !hasConversationPattern && // No turn-taking
            variance < 0.01 // Relatively consistent
        );
        
        if (isSingleSpeakerPattern) {
            return false; // This is likely just the candidate speaking
        }
        
        // REQUIRE MULTIPLE STRONG INDICATORS for detection
        const strongIndicators = [
            hasConversationPattern,
            isHighlyVariable && hasMultipleVoicePeaks,
            hasHumanSpeechDistribution && hasMultipleVoicePeaks,
            avgLevel > 0.2 && hasMultipleVoicePeaks && variance > 0.02
        ].filter(Boolean).length;
        
        // FINAL CHECK: Must have at least 2 strong indicators AND sustained high activity
        const sustainedHighActivity = recent.filter(level => level > 0.15).length >= 10;
        const multipleVoicesDetected = strongIndicators >= 2 && sustainedHighActivity;
        
        // Add additional safety check - ignore brief spikes
        const recentHigh = recent.slice(-5);
        const briefSpike = recentHigh.every(level => level > 0.2) && recent.slice(-10, -5).every(level => level < 0.05);
        
        return multipleVoicesDetected && !briefSpike;
    }
    
    async handleBackgroundVoiceViolation() {
        console.log('🚨🚨🚨 HANDLE BACKGROUND VOICE VIOLATION CALLED 🚨🚨🚨');
        
        this.voiceWarningCount++;
        
        console.log(`🚨 Background voice detected! Warning ${this.voiceWarningCount}/${this.settings.voiceWarningThreshold}`);
        console.log(`📊 Current voice warning count: ${this.voiceWarningCount}`);
        
        // Calculate current audio level for logging
        const currentAudioLevel = this.lastAudioLevels.length > 0 
            ? this.lastAudioLevels[this.lastAudioLevels.length - 1] 
            : 0;
        
        // Log violation to server
        try {
            await this.logAudioViolationToServer(this.voiceWarningCount, currentAudioLevel);
        } catch (error) {
            console.error('Failed to log audio violation to server:', error);
        }
        
        // Show warning to user
        this.showVoiceViolationWarning(this.voiceWarningCount);
        
        // Check if we've reached the threshold for termination - CRITICAL CHECK
        console.log(`🔍 Termination check: ${this.voiceWarningCount} >= ${this.settings.voiceWarningThreshold}?`);
        console.log(`🔍 DEBUG - Current settings object:`, this.settings);
        console.log(`🔍 DEBUG - voiceWarningThreshold type:`, typeof this.settings.voiceWarningThreshold, 'value:', this.settings.voiceWarningThreshold);
        
        if (this.voiceWarningCount >= this.settings.voiceWarningThreshold) {
            console.log('🔴🔴🔴 VOICE VIOLATION THRESHOLD REACHED - TERMINATING INTERVIEW 🔴🔴🔴');
            
            // Immediate termination
            setTimeout(() => {
                this.handleInterviewTermination(
                    `Interview terminated: ${this.voiceWarningCount} audio violations detected. Only the candidate should be audible during the interview.`
                );
            }, 100); // Small delay to ensure UI updates
            
            return;
        } else {
            console.log(`✅ Threshold not reached yet: ${this.voiceWarningCount}/${this.settings.voiceWarningThreshold}`);
        }
        
        console.log(`✅ Audio violation #${this.voiceWarningCount} processed. Continuing monitoring...`);
    }
    
    async logAudioViolationToServer(violationCount, audioLevel) {
        try {
            const response = await fetch(`/api/proctoring/log-audio-violation/${this.sessionId}/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    violation_count: violationCount,
                    audio_level: audioLevel,
                    description: `Background voice detected during interview (Warning #${violationCount}/${this.settings.voiceWarningThreshold})`
                })
            });
            
            const data = await response.json();
            
            if (data.success) {
                console.log(`✅ Audio violation logged to server (Warning #${violationCount})`);
                
                // Check if server says we should terminate
                if (data.should_terminate) {
                    console.log('🔴 Server confirmed interview termination due to audio violations');
                    this.handleInterviewTermination(data.termination_reason);
                }
            } else {
                console.error('Server failed to log audio violation:', data.error);
            }
            
        } catch (error) {
            console.error('Network error logging audio violation:', error);
        }
    }
    
    showVoiceViolationWarning(warningCount) {
        console.log(`🔊 SHOWING VOICE VIOLATION WARNING - Count: ${warningCount}`);
        
        const remainingWarnings = this.settings.voiceWarningThreshold - warningCount;
        let message;
        
        if (remainingWarnings > 0) {
            message = `⚠️ Background voice detected! Warning ${warningCount}/${this.settings.voiceWarningThreshold}. ${remainingWarnings} warnings remaining before interview termination.`;
        } else {
            message = `🔴 Final warning: Background voice detected! Interview will be terminated immediately if this continues.`;
        }
        
        console.log(`📢 Warning message: ${message}`);
        
        // Show visual warning
        this.showMessage(message, 'warning');
        
        // Add to current warnings with special styling for voice violations
        const voiceWarning = {
            type: 'BACKGROUND_VOICE',
            message: `Background voice detected (${warningCount}/${this.settings.voiceWarningThreshold})`,
            timestamp: new Date(),
            isVoiceViolation: true
        };
        
        this.currentWarnings.push(voiceWarning);
        
        // Remove warning after 8 seconds (longer for voice warnings)
        setTimeout(() => {
            this.currentWarnings = this.currentWarnings.filter(w => w !== voiceWarning);
            this.updateWarningDisplay();
        }, 8000);
        
        this.updateWarningDisplay();
        this.updateVoiceViolationCounter();
        
        console.log(`✅ Voice violation warning display completed`);
    }
    
    updateVoiceViolationCounter() {
        // UI elements removed - method kept for compatibility
        console.log(`🔢 Voice violation counter update - Count: ${this.voiceWarningCount}`);
    }

    async processFrame() {
        if (!this.isActive) {
            console.warn('⚠️ Frame processing skipped - monitoring not active');
            return;
        }
        
        const frameData = this.captureFrame();
        
        // Skip processing if no valid frame data
        if (!frameData) {
            console.warn('⚠️ Skipping frame processing - no valid frame data captured');
            
            // Increment failed capture counter
            this.failedCaptureCount = (this.failedCaptureCount || 0) + 1;
            
            // Show warning if too many failures
            if (this.failedCaptureCount >= 5 && this.failedCaptureCount % 5 === 0) {
                console.error(`❌ ${this.failedCaptureCount} consecutive frame capture failures`);
                this.showMessage('Camera may have issues. Please check your camera connection.', 'warning');
            }
            
            return;
        }
        
        // Reset failed capture counter on success
        this.failedCaptureCount = 0;
        
        try {
            const startTime = Date.now();
            
            // Add timeout to prevent hanging
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 10000); // 10 second timeout
            
            const response = await fetch(`/api/proctoring/process/${this.sessionId}/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    frame_data: frameData
                }),
                signal: controller.signal
            });
            
            clearTimeout(timeoutId);
            const processingTime = Date.now() - startTime;
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            
            // Log processing time occasionally
            if (!this.lastProcessingLog || Date.now() - this.lastProcessingLog > 30000) {
                console.log(`🔍 Frame processing took ${processingTime}ms`);
                this.lastProcessingLog = Date.now();
            }
            
            // Skip processing if it took too long (potential performance issue)
            if (processingTime > 5000) {
                console.warn(`⚠️ Frame processing took ${processingTime}ms - skipping to prevent freeze`);
                return;
            }
            
            if (data.success) {
                // Enhanced logging for debugging multiple faces detection
                if (data.detection && data.detection.face_count > 1) {
                    console.warn(`🚨 MULTIPLE FACES DETECTED: ${data.detection.face_count} faces found!`);
                }
                
                if (data.violations && data.violations.current && data.violations.current.length > 0) {
                    console.log(`⚠️ Violations detected:`, data.violations.current);
                }
                
                this.handleDetectionResult(data);
                
                // Reset consecutive error counter
                this.consecutiveProcessingErrors = 0;
                
            } else {
                console.error('❌ Frame processing failed on server:', data.error);
                
                // Track consecutive errors
                this.consecutiveProcessingErrors = (this.consecutiveProcessingErrors || 0) + 1;
                
                if (this.consecutiveProcessingErrors >= 3) {
                    console.error(`❌ ${this.consecutiveProcessingErrors} consecutive processing errors`);
                    this.showMessage('Face detection system may be experiencing issues.', 'warning');
                }
            }
            
        } catch (error) {
            console.error('❌ Failed to process frame:', error);
            console.error('❌ Error details:', error.message);
            
            // Handle specific timeout errors
            if (error.name === 'AbortError') {
                console.warn('⏰ Frame processing timed out - preventing system freeze');
                this.consecutiveTimeouts = (this.consecutiveTimeouts || 0) + 1;
                
                // If too many timeouts, reduce frequency
                if (this.consecutiveTimeouts >= 3) {
                    console.warn('🐌 Reducing face detection frequency due to timeouts');
                    clearInterval(this.detectionTimer);
                    this.settings.detectionInterval = Math.min(this.settings.detectionInterval * 1.5, 15000);
                    this.startMonitoring();
                }
                
                return; // Skip further processing
            }
            
            // Track network/processing errors
            this.networkErrorCount = (this.networkErrorCount || 0) + 1;
            
            if (this.networkErrorCount % 5 === 0) {
                console.error(`❌ ${this.networkErrorCount} network/processing errors encountered`);
                this.showMessage('Connection issues detected. Monitoring may be affected.', 'error');
                
                // If too many errors, temporarily pause monitoring
                if (this.networkErrorCount >= 15) {
                    console.error('Too many errors - temporarily pausing face detection');
                    clearInterval(this.detectionTimer);
                    
                    setTimeout(() => {
                        console.log('Re-enabling face detection with reduced frequency');
                        this.settings.detectionInterval = 10000; // 10 seconds
                        this.startMonitoring();
                        this.networkErrorCount = 0; // Reset counter
                    }, 30000);
                }
            }
        }
    }
    
    handleDetectionResult(data) {
        const { detection, violations, actions } = data;
        
        // Store the complete detection result for access by warning functions
        this.lastDetectionResult = detection;
        
        // Update status indicators
        this.updateStatusIndicators(detection);

        // Cache any object warning so UI messages can reflect detected class names
        this.objectWarningMessage = detection?.object_warning || null;
        this.yoloPersonCount = detection?.yolo_person_count || 0;

        if (detection?.objects_detected && detection.objects_detected.length > 0) {
            console.log('🧭 Object detection results:', detection.objects_detected);
            
            // Check for unauthorized objects specifically
            const unauthorizedObjects = detection.objects_detected.filter(obj => 
                ['cell phone', 'laptop', 'book', 'bottle', 'remote', 'mouse', 'keyboard', 'cup', 'wine glass'].includes(obj.label)
            );
            
            if (unauthorizedObjects.length > 0) {
                console.log('🚨 UNAUTHORIZED OBJECTS DETECTED:', unauthorizedObjects);
                unauthorizedObjects.forEach(obj => {
                    console.log(`  - ${obj.label}: ${(obj.confidence * 100).toFixed(1)}% confidence`);
                });
            }
        }

        if (this.yoloPersonCount > 0) {
            console.log(`🧍 YOLO detected ${this.yoloPersonCount} person${this.yoloPersonCount > 1 ? 's' : ''}.`);
        }
        
        // Handle violations
        if (violations.current && violations.current.length > 0) {
            this.handleViolations(violations.current);
        }
        
        // Update violation counter
        this.updateViolationCounter(violations.total_count, violations.violation_percentage);
        
        // Check for termination
        if (actions.should_terminate) {
            this.handleInterviewTermination(data.termination_reason);
        }
    }
    
    updateStatusIndicators(detection) {
        const statusDot = document.getElementById('status-dot');
        const statusText = document.getElementById('status-text');
        
        // Check if elements exist before trying to access them
        if (statusDot && statusText) {
            if (detection.face_detected && detection.eyes_detected) {
                statusDot.style.background = '#28a745'; // Green
                statusText.textContent = 'Monitoring Active';
                statusText.style.color = '#28a745';
            } else if (detection.face_detected) {
                statusDot.style.background = '#ffc107'; // Yellow
                statusText.textContent = 'Face Detected';
                statusText.style.color = '#ffc107';
            } else {
                statusDot.style.background = '#dc3545'; // Red
                statusText.textContent = 'No Face Detected';
                statusText.style.color = '#dc3545';
            }
        }
        
        // Update video border color
        if (this.videoElement) {
            if (detection.face_detected && detection.eyes_detected && detection.looking_at_camera) {
                this.videoElement.style.borderColor = '#28a745';
            } else if (detection.face_detected) {
                this.videoElement.style.borderColor = '#ffc107';
            } else {
                this.videoElement.style.borderColor = '#dc3545';
            }
        }
    }
    
    handleViolations(violations) {
        violations.forEach(violation => {
            this.showViolationWarning(violation);
        });
    }
    
    showViolationWarning(violation) {
        const now = Date.now();
        
        // Check if this warning type is in cooldown
        if (this.warningCooldowns[violation] && (now - this.warningCooldowns[violation]) < this.settings.warningCooldownTime) {
            const remainingCooldown = Math.ceil((this.settings.warningCooldownTime - (now - this.warningCooldowns[violation])) / 1000);
            console.log(`⏰ Warning '${violation}' is in cooldown for ${remainingCooldown} more seconds`);
            return; // Skip showing warning during cooldown
        }
        
        const warningMessages = {
            'NO_FACE': 'Please ensure your face is visible to the camera',
            'MULTIPLE_FACES': 'Multiple people detected. Only the candidate should be visible',
            'EYES_CLOSED': 'Please keep your eyes open during the interview',
            'LOOKING_AWAY': 'Please look at the camera/screen',
            'FACE_NOT_CLEAR': 'Please ensure your face is clearly visible',
            'TECHNICAL_ERROR': 'Technical error in monitoring system',
            'UNAUTHORIZED_OBJECT': 'Unauthorized object detected in the camera view'
        };
        
        const baseMessage = warningMessages[violation] || 'Monitoring violation detected';
        let finalMessage = baseMessage;

        if (violation === 'UNAUTHORIZED_OBJECT' && this.objectWarningMessage) {
            finalMessage = this.objectWarningMessage;
        } else if (violation === 'MULTIPLE_FACES' && this.yoloPersonCount > 1) {
            finalMessage = `Multiple people detected (${this.yoloPersonCount})`;
        }
        const cooldownMessage = `${finalMessage} (Next check in 20 seconds)`;
        
        // Set cooldown for this warning type
        this.warningCooldowns[violation] = now;
        console.log(`⚠️ Showing warning: ${violation} - Next warning in 20 seconds`);
        
        // Show prominent warning for unauthorized objects
        if (violation === 'UNAUTHORIZED_OBJECT') {
            // Extract object name and confidence from the last detected objects
            const lastDetectedObjects = this.lastDetectionResult?.objects_detected || [];
            const unauthorizedObject = lastDetectedObjects.find(obj => 
                ['cell phone', 'laptop', 'book', 'bottle', 'remote', 'mouse', 'keyboard'].includes(obj.label)
            );
            
            if (unauthorizedObject && window.showObjectDetectionWarning) {
                window.showObjectDetectionWarning(unauthorizedObject.label, unauthorizedObject.confidence);
                console.log(`🚨 OBJECT VIOLATION: ${unauthorizedObject.label} detected with ${(unauthorizedObject.confidence * 100).toFixed(1)}% confidence`);
            } else if (window.showObjectDetectionWarning) {
                // Fallback if we can't find the specific object
                window.showObjectDetectionWarning('unauthorized object', 0.5);
            }
        }
        
        this.showMessage(cooldownMessage, 'warning');
        
        // Add to current warnings
        this.currentWarnings.push({
            type: violation,
            message: finalMessage,
            timestamp: new Date()
        });

        if (violation === 'UNAUTHORIZED_OBJECT') {
            this.objectWarningMessage = null;
        }
        
        // Remove warning after 5 seconds
        setTimeout(() => {
            this.currentWarnings = this.currentWarnings.filter(w => w.type !== violation);
            this.updateWarningDisplay();
        }, 5000);
        
        this.updateWarningDisplay();
    }
    
    updateWarningDisplay() {
        // Warning display removed - method kept for compatibility
        console.log(`📋 Warning display update - ${this.currentWarnings.length} warnings`);
    }
    
    testWarningSystem() {
        console.log('🧪 Testing warning system...');
        
        // Test visual violation warning
        setTimeout(() => {
            console.log('Testing visual violation warning...');
            this.showViolationWarning('NO_FACE');
        }, 2000);
        
        // Test voice violation warning  
        setTimeout(() => {
            console.log('Testing voice violation warning...');
            this.voiceWarningCount = 1;
            this.showVoiceViolationWarning(1);
        }, 4000);
        

        
        // Make test functions available globally for manual testing
        window.testViolationWarning = (type = 'NO_FACE') => {
            console.log(`🧪 Manual test: ${type}`);
            this.showViolationWarning(type);
        };
        
        window.testVoiceWarning = () => {
            console.log('🧪 Manual voice warning test');
            this.voiceWarningCount++;
            this.showVoiceViolationWarning(this.voiceWarningCount);
        };
        
        window.simulateBackgroundVoice = () => {
            console.log('🧪 Simulating background voice detection');
            this.handleBackgroundVoiceViolation();
        };
        
        window.testMultipleFaces = () => {
            console.log('🧪 Testing multiple faces detection warning');
            this.showViolationWarning('MULTIPLE_FACES');
        };
        
        window.testAllViolations = () => {
            console.log('🧪 Testing all violation types...');
            const violations = ['NO_FACE', 'MULTIPLE_FACES', 'EYES_CLOSED', 'LOOKING_AWAY', 'FACE_NOT_CLEAR', 'UNAUTHORIZED_OBJECT'];
            violations.forEach((violation, index) => {
                setTimeout(() => {
                    console.log(`Testing ${violation}...`);
                    this.showViolationWarning(violation);
                }, index * 2000); // 2 seconds apart to test cooldown
            });
        };
        
        window.debugFaceDetection = () => {
            console.log('🔍 Current face detection status:');
            console.log('  - Session ID:', this.sessionId);
            console.log('  - Detection active:', this.isActive);
            console.log('  - Detection interval:', this.settings.detectionInterval);
            console.log('  - Last detection time:', this.lastDetectionTime);
            console.log('  - Warning cooldowns:', this.warningCooldowns);
            console.log('  - Violation count:', this.violationCount);
            
            // Manually trigger a detection to test API
            if (this.videoElement) {
                console.log('🎯 Manually triggering face detection...');
                this.processFrame();
            } else {
                console.log('❌ No video element found for detection');
            }
        };
        

        

        


        

        

        

        
        window.forceViolationTest = () => {
            console.log('🚨 === FORCING VIOLATION TESTS ===');
            
            // Test visual violation
            setTimeout(() => {
                console.log('Testing visual violation...');
                this.violationCount++;
                this.updateViolationCounter(this.violationCount, (this.violationCount / this.settings.maxVisualViolations) * 100);
                this.showViolationWarning('NO_FACE');
            }, 1000);
            
            // Test voice violation
            setTimeout(() => {
                console.log('Testing voice violation...');
                this.lastVoiceDetectionTime = 0; // Reset cooldown
                this.handleBackgroundVoiceViolation();
            }, 3000);
            
            console.log('� Violation tests scheduled...');
        };
        
        window.resetCounters = () => {
            console.log('🔄 Resetting all counters...');
            this.violationCount = 0;
            this.voiceWarningCount = 0;
            this.currentWarnings = [];
            this.updateViolationCounter(0, 0);
            this.updateVoiceViolationCounter();
            this.updateWarningDisplay();
            console.log('✅ Counters reset');
        };
        
        window.simulateInterviewFlow = () => {
            console.log('🎭 === SIMULATING INTERVIEW FLOW ===');
            
            let step = 0;
            const steps = [
                () => {
                    console.log('Step 1: Normal monitoring (no violations)');
                    this.showMessage('Interview monitoring active - everything looks good!', 'success');
                },
                () => {
                    console.log('Step 2: First visual violation');
                    this.violationCount = 1;
                    this.updateViolationCounter(1, 10);
                    this.showViolationWarning('LOOKING_AWAY');
                },
                () => {
                    console.log('Step 3: First audio violation');
                    this.lastVoiceDetectionTime = 0;
                    this.handleBackgroundVoiceViolation();
                },
                () => {
                    console.log('Step 4: Multiple violations');
                    this.violationCount = 3;
                    this.updateViolationCounter(3, 30);
                    this.lastVoiceDetectionTime = 0;
                    this.handleBackgroundVoiceViolation();
                },
                () => {
                    console.log('Step 5: High violation count');
                    this.violationCount = 7;
                    this.updateViolationCounter(7, 70);
                    for (let i = 0; i < 2; i++) {
                        setTimeout(() => {
                            this.lastVoiceDetectionTime = 0;
                            this.handleBackgroundVoiceViolation();
                        }, i * 2000);
                    }
                }
            ];
            
            const runStep = () => {
                if (step < steps.length) {
                    steps[step]();
                    step++;
                    setTimeout(runStep, 5000); // 5 seconds between steps
                } else {
                    console.log('🎭 Interview flow simulation complete');
                }
            };
            
            runStep();
        };
        
        console.log('�🔧 Debug functions available:');
        console.log('  - debugProctoringSystem() - Full system status');
        console.log('  - testFullSystem() - Complete system test');
        console.log('  - forceViolationTest() - Force violation tests');
        console.log('  - resetCounters() - Reset all counters');
        console.log('  - simulateInterviewFlow() - Simulate full interview');
        console.log('  - testViolationWarning(type)');
        console.log('  - testVoiceWarning()');
        console.log('  - simulateBackgroundVoice()');
        console.log('  - forceAudioDetection()');
        console.log('  - checkAudioStatus()');
        console.log('  - startContinuousAudioTest() - Tests every 15s');
        console.log('  - stopContinuousAudioTest() - Stops continuous testing');
    }

    updateViolationCounter(count, percentage) {
        // UI elements removed - method kept for compatibility
        console.log(`📊 Violation counter update - Count: ${count}, Percentage: ${percentage}%`);
        this.violationCount = count;
        
        // Force update voice violation counter too to keep them in sync
        this.updateVoiceViolationCounter();
    }
    
    showMessage(message, type = 'info', isHtml = false) {
        // Check if audio warnings should be suppressed
        if (this.settings.suppressAudioWarnings && 
            (message.includes('Audio') || message.includes('audio') || 
             message.includes('🎤') || message.includes('microphone') ||
             message.includes('stream health') || message.includes('muted tracks') ||
             message.includes('recovery') || message.includes('all zeros'))) {
            // Log to console instead of showing UI notification
            console.log(`🔇 Suppressed audio warning (${type}): ${message}`);
            return;
        }
        
        // Create toast notification
        const toast = document.createElement('div');
        toast.style.cssText = `
            position: fixed;
            top: 20px;
            left: 50%;
            transform: translateX(-50%);
            z-index: 10001;
            padding: 12px 20px;
            border-radius: 6px;
            font-size: 14px;
            font-weight: bold;
            max-width: 500px;
            text-align: left;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        `;
        
        const colors = {
            'info': { bg: '#d1ecf1', text: '#0c5460', border: '#b6d4ea' },
            'success': { bg: '#d4edda', text: '#155724', border: '#c3e6cb' },
            'warning': { bg: '#fff3cd', text: '#856404', border: '#ffeaa7' },
            'error': { bg: '#f8d7da', text: '#721c24', border: '#f5c6cb' }
        };
        
        const color = colors[type] || colors.info;
        toast.style.background = color.bg;
        toast.style.color = color.text;
        toast.style.border = `1px solid ${color.border}`;
        
        // Handle HTML content vs plain text
        if (isHtml) {
            toast.innerHTML = message;
        } else {
            toast.textContent = message;
        }
        
        document.body.appendChild(toast);
        
        // Enhanced auto-removal timing based on message type and content
        let timeout = 4000; // Default 4 seconds
        if (type === 'error') timeout = 8000; // Errors shown longer
        if (type === 'warning' && (message.includes('troubleshooting') || message.includes('recovery'))) {
            timeout = 12000; // Important warnings shown much longer
        }
        if (isHtml) timeout = Math.max(timeout, 6000); // HTML messages need more time
        
        // Add close button for important messages
        if (timeout > 6000 || isHtml) {
            const closeBtn = document.createElement('button');
            closeBtn.innerHTML = '×';
            closeBtn.style.cssText = `
                position: absolute;
                top: 5px;
                right: 8px;
                background: none;
                border: none;
                font-size: 16px;
                cursor: pointer;
                color: ${color.text};
                opacity: 0.7;
            `;
            closeBtn.onclick = () => {
                if (toast.parentNode) {
                    toast.parentNode.removeChild(toast);
                }
            };
            toast.appendChild(closeBtn);
            toast.style.position = 'relative';
            toast.style.paddingRight = '30px';
        }
        
        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, timeout);
    }
    
    handleInterviewTermination(reason) {
        console.log('🔴 INTERVIEW TERMINATION TRIGGERED:', reason);
        
        // Mark interview as terminated
        this.isTerminated = true;
        
        // Stop all monitoring immediately
        this.stopProctoring();
        
        // Stop recording if active
        if (window.interviewRecorder && window.interviewRecorder.isRecording) {
            console.log('🎬 Stopping interview recording due to termination...');
            window.interviewRecorder.stopRecording().catch(console.error);
        }
        
        // Show termination message and redirect
        this.showTerminationDialog(reason);
        
        // Force redirect after a short delay if modal doesn't work
        setTimeout(() => {
            if (this.isTerminated) {
                console.log('🔄 Force redirecting to termination page...');
                window.location.href = '/interview-terminated/';
            }
        }, 5000);
    }
    
    showTerminationDialog(reason) {
        // Create modal overlay
        const overlay = document.createElement('div');
        overlay.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.8);
            z-index: 10002;
            display: flex;
            align-items: center;
            justify-content: center;
        `;
        
        const modal = document.createElement('div');
        modal.style.cssText = `
            background: white;
            padding: 30px;
            border-radius: 10px;
            max-width: 500px;
            text-align: center;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5);
        `;
        
        modal.innerHTML = `
            <div style="color: #dc3545; font-size: 48px; margin-bottom: 20px;">⚠️</div>
            <h2 style="color: #dc3545; margin-bottom: 15px;">Interview Terminated</h2>
            <p style="margin-bottom: 20px; color: #6c757d; font-weight: bold;">${reason}</p>
            <p style="margin-bottom: 20px; font-size: 14px;">
                The interview has been automatically terminated due to audio monitoring violations. 
                This is final and the interview cannot be resumed.
            </p>
            <div style="margin-bottom: 20px; padding: 10px; background: #f8f9fa; border-radius: 5px;">
                <strong>What happens next:</strong><br>
                • Your responses have been saved<br>
                • You will be redirected to the termination page<br>
                • Contact your interviewer if needed
            </div>
            <button id="close-interview" style="
                background: #dc3545;
                color: white;
                border: none;
                padding: 12px 24px;
                border-radius: 6px;
                cursor: pointer;
                font-size: 16px;
                margin-right: 10px;
            ">End Interview</button>
            <div style="margin-top: 10px; font-size: 12px; color: #666;">
                Redirecting automatically in <span id="countdown">10</span> seconds...
            </div>
        `;
        
        overlay.appendChild(modal);
        document.body.appendChild(overlay);
        
        // Countdown timer
        let countdown = 10;
        const countdownElement = document.getElementById('countdown');
        const countdownTimer = setInterval(() => {
            countdown--;
            if (countdownElement) {
                countdownElement.textContent = countdown;
            }
            if (countdown <= 0) {
                clearInterval(countdownTimer);
                this.redirectToTerminationPage();
            }
        }, 1000);
        
        // Handle close button
        document.getElementById('close-interview').onclick = () => {
            clearInterval(countdownTimer);
            this.redirectToTerminationPage();
        };
    }
    
    redirectToTerminationPage() {
        console.log('🔄 Redirecting to termination page...');
        
        // Try multiple redirect methods
        try {
            // First try: direct navigation
            window.location.href = '/interview-terminated/';
        } catch (error) {
            console.error('Primary redirect failed:', error);
            try {
                // Second try: replace current page
                window.location.replace('/');
            } catch (error2) {
                console.error('Secondary redirect failed:', error2);
                // Last resort: reload to home
                window.location.reload();
            }
        }
    }
    
    async stopProctoring() {
        console.log('Stopping proctoring...');
        
        this.isActive = false;
        
        if (this.detectionTimer) {
            clearInterval(this.detectionTimer);
            this.detectionTimer = null;
        }
        
        // Clean up audio monitoring
        if (this.audioMonitoringTimer) {
            clearInterval(this.audioMonitoringTimer);
            this.audioMonitoringTimer = null;
        }
        
        // Clean up audio health check
        if (this.audioHealthCheckTimer) {
            clearInterval(this.audioHealthCheckTimer);
            this.audioHealthCheckTimer = null;
        }
        
        // Clean up continuous test timer
        if (this.continuousTestTimer) {
            clearInterval(this.continuousTestTimer);
            this.continuousTestTimer = null;
        }
        
        // Clean up audio context
        if (this.audioContext) {
            try {
                await this.audioContext.close();
                this.audioContext = null;
            } catch (error) {
                console.error('Error closing audio context:', error);
            }
        }
        
        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
            this.stream = null;
        }
        
        try {
            await fetch(`/api/proctoring/stop/${this.sessionId}/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
        } catch (error) {
            console.error('Failed to stop proctoring on server:', error);
        }
        
        // Update UI
        const statusDot = document.getElementById('status-dot');
        const statusText = document.getElementById('status-text');
        if (statusDot && statusText) {
            statusDot.style.background = '#6c757d';
            statusText.textContent = 'Monitoring Stopped';
            statusText.style.color = '#6c757d';
        }
    }
    
    toggleMinimize(container) {
        const video = container.querySelector('#proctoring-video');
        
        if (video.style.display === 'none') {
            // Expand
            video.style.display = 'block';
            container.style.maxWidth = '300px';
        } else {
            // Minimize
            video.style.display = 'none';
            container.style.maxWidth = '200px';
        }
    }
    
    getCSRFToken() {
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [name, value] = cookie.trim().split('=');
            if (name === 'csrftoken') {
                return value;
            }
        }
        return '';
    }
    
    // Cleanup on page unload
    runSystemHealthCheck(suppressWarnings = false) {
        console.log('🏥 === SYSTEM HEALTH CHECK ===');
        
        let issues = [];
        let warnings = [];
        
        // Check video system
        if (!this.videoElement || this.videoElement.readyState < 2) {
            issues.push('Video element not ready');
        } else if (!this.videoElement.videoWidth || !this.videoElement.videoHeight) {
            issues.push('Video dimensions invalid');
        } else {
            console.log('✅ Video system: OK');
        }
        
        // Check audio system - be more lenient during initial startup
        if (!this.settings.audioDetectionEnabled) {
            // Only show warning if system has been running for a while
            if (!suppressWarnings && this.initializationTime && (Date.now() - this.initializationTime) > 30000) {
                warnings.push('Audio detection disabled');
            } else {
                console.log('ℹ️ Audio detection disabled (normal during startup)');
            }
        } else if (!this.audioContext) {
            // Only report as an issue if we've had enough time to initialize
            const timeSinceInit = this.initializationTime ? (Date.now() - this.initializationTime) : 0;
            if (timeSinceInit > 10000) { // 10 seconds grace period
                issues.push('Audio context not initialized');
            } else {
                console.log('ℹ️ Audio context still initializing...');
            }
        } else if (this.audioContext.state === 'suspended') {
            // Don't warn about suspended context during initial startup
            if (!suppressWarnings && this.initializationTime && (Date.now() - this.initializationTime) > 10000) {
                warnings.push('Audio context suspended (click anywhere to activate)');
            } else {
                console.log('ℹ️ Audio context suspended (normal during startup)');
            }
        } else if (!this.audioAnalyser) {
            issues.push('Audio analyser not available');
        } else {
            console.log('✅ Audio system: OK');
        }
        
        // Check UI elements
        const requiredElements = [
            'voice-violation-count',
            'visual-violation-count', 
            'violation-progress',
            'proctoring-container'
        ];
        
        const missingElements = requiredElements.filter(id => !document.getElementById(id));
        if (missingElements.length > 0) {
            issues.push(`Missing UI elements: ${missingElements.join(', ')}`);
        } else {
            console.log('✅ UI elements: OK');
        }
        
        // Check monitoring timers
        if (!this.detectionTimer) {
            issues.push('Video detection timer not running');
        } else {
            console.log('✅ Video monitoring: OK');
        }
        
        if (this.settings.audioDetectionEnabled && !this.audioMonitoringTimer) {
            // Only report as an issue if we've had enough time to initialize
            const timeSinceInit = this.initializationTime ? (Date.now() - this.initializationTime) : 0;
            if (timeSinceInit > 10000) { // 10 seconds grace period
                issues.push('Audio monitoring timer not running');
            } else {
                console.log('ℹ️ Audio monitoring timer still initializing...');
            }
        } else if (this.settings.audioDetectionEnabled) {
            console.log('✅ Audio monitoring: OK');
        }
        
        // Report results - only show user messages if not suppressed
        if (issues.length === 0 && warnings.length === 0) {
            console.log('🎉 System health check: ALL SYSTEMS GO');
            if (!suppressWarnings) {
                this.showMessage('Proctoring system fully operational', 'success');
            }
        } else {
            if (issues.length > 0) {
                console.error('❌ Critical issues found:', issues);
                if (!suppressWarnings) {
                    this.showMessage(`System issues detected: ${issues.join(', ')}`, 'error');
                }
            }
            if (warnings.length > 0 && !suppressWarnings) {
                console.warn('⚠️ Warnings:', warnings);
                this.showMessage(`System warnings: ${warnings.join(', ')}`, 'warning');
            }
        }
        
        console.log('🏥 === HEALTH CHECK COMPLETE ===');
        
        // Schedule next health check in 2 minutes (without suppression after startup period)
        setTimeout(() => {
            if (this.isActive) {
                this.runSystemHealthCheck(false);
            }
        }, 120000);
    }
    
    destroy() {
        this.stopProctoring();
        
        const container = document.getElementById('proctoring-container');
        if (container) {
            container.remove();
        }
    }
}

// Global function to toggle video size
function toggleVideoSize() {
    const video = document.getElementById('proctoring-video');
    const container = document.getElementById('proctoring-container');
    const expandBtn = document.getElementById('expand-video-btn');
    
    if (!video || !container || !expandBtn) return;
    
    const isExpanded = video.style.width === '400px';
    
    if (isExpanded) {
        // Collapse to normal size
        video.style.width = '100%';
        video.style.maxWidth = '250px';
        video.style.height = '140px';
        container.style.maxWidth = '280px';
        expandBtn.textContent = '📺 Expand';
        expandBtn.title = 'Expand video view';
    } else {
        // Expand to larger size
        video.style.width = '400px';
        video.style.maxWidth = '400px';
        video.style.height = '300px';
        container.style.maxWidth = '420px';
        expandBtn.textContent = '📱 Collapse';
        expandBtn.title = 'Collapse video view';
    }
}

// Global function to view complete interview recording
function viewCompleteRecording() {
    // Create modal overlay for full recording view
    const existingModal = document.getElementById('recording-modal');
    if (existingModal) {
        existingModal.remove();
    }
    
    const modal = document.createElement('div');
    modal.id = 'recording-modal';
    modal.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.8);
        z-index: 20000;
        display: flex;
        justify-content: center;
        align-items: center;
    `;
    
    const modalContent = document.createElement('div');
    modalContent.style.cssText = `
        background: white;
        border-radius: 15px;
        padding: 20px;
        max-width: 90%;
        max-height: 90%;
        display: flex;
        flex-direction: column;
    `;
    
    modalContent.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px;">
            <h3 style="margin: 0; color: #333;">Complete Interview Recording</h3>
            <button onclick="closeRecordingModal()" style="
                background: #dc3545;
                color: white;
                border: none;
                border-radius: 50%;
                width: 30px;
                height: 30px;
                cursor: pointer;
                font-size: 16px;
            ">×</button>
        </div>
        <div style="text-align: center;">
            <video id="full-recording-video" controls style="
                width: 100%;
                max-width: 800px;
                height: auto;
                border-radius: 10px;
                background: #000;
            ">
                <source src="" type="video/webm">
                Your browser does not support the video tag.
            </video>
            <div style="margin-top: 10px; color: #666; font-size: 14px;">
                <p>📹 This shows your complete interview recording with all interactions</p>
                <p>🔍 Proctoring events and violations are logged in the metadata</p>
                <p>⚠️ Note: Recording will be available after the interview session ends</p>
            </div>
        </div>
    `;
    
    modal.appendChild(modalContent);
    document.body.appendChild(modal);
    
    // Close modal when clicking outside
    modal.addEventListener('click', function(e) {
        if (e.target === modal) {
            closeRecordingModal();
        }
    });
    
    // Try to load actual recording if available
    loadInterviewRecording();
}

// Function to close recording modal
function closeRecordingModal() {
    const modal = document.getElementById('recording-modal');
    if (modal) {
        modal.remove();
    }
}

// Function to load actual interview recording
async function loadInterviewRecording() {
    try {
        const sessionIdElement = document.querySelector('[data-session-id]');
        if (!sessionIdElement) return;
        
        const sessionId = sessionIdElement.getAttribute('data-session-id');
        
        // Try to get recording status from Python backend
        const response = await fetch('/api/python-recording/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                action: 'get_status',
                session_id: sessionId
            })
        });
        
        const result = await response.json();
        
        if (result.success && result.status.recording_directory) {
            const fullVideo = document.getElementById('full-recording-video');
            if (fullVideo) {
                // Note: In production, you'd need to serve the video file through Django
                // For now, show the current live stream
                const currentVideo = document.getElementById('proctoring-video');
                if (currentVideo && currentVideo.srcObject) {
                    fullVideo.srcObject = currentVideo.srcObject;
                }
            }
        }
        
    } catch (error) {
        console.error('Failed to load recording:', error);
    }
}

// Auto-initialize if session ID is available
// Only initialize InterviewProctoring if not already declared
document.addEventListener('DOMContentLoaded', function() {
    const sessionIdElement = document.querySelector('[data-session-id]');
    if (sessionIdElement) {
        const sessionId = sessionIdElement.getAttribute('data-session-id');
        if (!window.interviewProctoring) {
            window.interviewProctoring = new InterviewProctoring(sessionId, {
                detectionInterval: 5000,
                baselineSetup: true,
                autoTerminate: true
            });
        }
        window.addEventListener('beforeunload', function() {
            if (window.interviewProctoring) {
                window.interviewProctoring.destroy();
            }
        });
    }
});

// Global debugging functions for the browser console
window.debugAudio = {
    // Test if audio monitoring is active
    testActive: function() {
        if (!window.interviewProctoring) {
            console.log('❌ No proctoring system found');
            return false;
        }
        
        const p = window.interviewProctoring;
        console.log('🔍 Audio System Status:');
        console.log('  - Proctoring active:', p.isActive);
        console.log('  - Audio detection enabled:', p.settings?.audioDetectionEnabled);
        console.log('  - Audio context:', p.audioContext?.state || 'null');
        console.log('  - Audio analyser:', !!p.audioAnalyser);
        console.log('  - Voice warnings:', p.voiceWarningCount || 0);
        console.log('  - Stream active:', !!p.stream);
        
        if (p.stream) {
            const audioTracks = p.stream.getAudioTracks();
            console.log('  - Audio tracks:', audioTracks.length);
            audioTracks.forEach((track, i) => {
                console.log(`    Track ${i}: enabled=${track.enabled}, readyState=${track.readyState}`);
            });
        }
        
        return p.isActive && p.audioContext && p.audioAnalyser;
    },
    
    // Force audio system activation
    forceActivate: async function() {
        if (!window.interviewProctoring) {
            console.log('❌ No proctoring system found');
            return;
        }
        
        console.log('🔧 Forcing audio activation...');
        await window.interviewProctoring.forceAudioActivation();
    },
    
    // Test voice detection
    testVoice: function() {
        if (!window.interviewProctoring) {
            console.log('❌ No proctoring system found');
            return;
        }
        
        console.log('🧪 Testing voice detection...');
        window.interviewProctoring.forceAudioTest();
    },
    
    // Get current audio level
    getLevel: function() {
        if (!window.interviewProctoring?.audioAnalyser) {
            console.log('❌ No audio analyser available');
            return 0;
        }
        
        const analyser = window.interviewProctoring.audioAnalyser;
        const bufferLength = analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);
        analyser.getByteFrequencyData(dataArray);
        
        let sum = 0;
        for (let i = 0; i < bufferLength; i++) {
            sum += dataArray[i];
        }
        const avgLevel = sum / bufferLength;
        const normalizedLevel = avgLevel / 255;
        
        console.log(`🎤 Current audio level: ${normalizedLevel.toFixed(4)} (${avgLevel.toFixed(1)}/255)`);
        return normalizedLevel;
    },
    
    // Run comprehensive audio diagnostics
    runDiagnostics: function() {
        console.log('🔬 === COMPREHENSIVE AUDIO DIAGNOSTICS ===');
        
        // 1. Browser compatibility check
        console.log('1️⃣ Browser Support:');
        console.log('  - getUserMedia:', !!navigator.mediaDevices?.getUserMedia);
        console.log('  - AudioContext:', !!(window.AudioContext || window.webkitAudioContext));
        console.log('  - MediaRecorder:', !!window.MediaRecorder);
        
        // 2. Permissions check
        console.log('2️⃣ Permissions:');
        if (navigator.permissions) {
            navigator.permissions.query({name: 'microphone'}).then(result => {
                console.log('  - Microphone permission:', result.state);
            });
        } else {
            console.log('  - Permissions API not available');
        }
        
        // 3. Device enumeration
        console.log('3️⃣ Available Devices:');
        if (navigator.mediaDevices?.enumerateDevices) {
            navigator.mediaDevices.enumerateDevices().then(devices => {
                const audioInputs = devices.filter(d => d.kind === 'audioinput');
                console.log(`  - Audio input devices found: ${audioInputs.length}`);
                audioInputs.forEach((device, i) => {
                    console.log(`    Device ${i}: ${device.label || 'Unnamed'} (${device.deviceId})`);
                });
            });
        }
        
        // 4. Current system state
        console.log('4️⃣ Current System State:');
        const result = this.testActive();
        console.log('  - System functional:', result);
        
        // 5. Audio level test
        console.log('5️⃣ Audio Level Test:');
        const level = this.getLevel();
        if (level > 0) {
            console.log('  - Audio input detected: ✅');
        } else {
            console.log('  - No audio input: ❌');
        }
        
        // 6. Connection health check
        console.log('6️⃣ Connection Health:');
        if (window.interviewProctoring?.connectionHealth) {
            const health = window.interviewProctoring.connectionHealth;
            console.log('  - Health score:', health.healthScore || 'Unknown');
            console.log('  - Last activity:', new Date(health.lastValidLevel).toLocaleTimeString());
            console.log('  - Consecutive zeros:', health.consecutiveZeros || 0);
            console.log('  - Recovery attempts:', health.recoveryAttempts || 0);
        } else {
            console.log('  - No connection health data available');
        }
        
        // 7. Stream health check
        console.log('7️⃣ Stream Health:');
        if (window.interviewProctoring?.stream) {
            const stream = window.interviewProctoring.stream;
            const audioTracks = stream.getAudioTracks();
            console.log(`  - Audio tracks: ${audioTracks.length}`);
            audioTracks.forEach((track, i) => {
                console.log(`    Track ${i}: ${track.readyState}, enabled: ${track.enabled}, muted: ${track.muted}`);
            });
        } else {
            console.log('  - No stream available');
        }
        
        // 8. Stability metrics
        console.log('8️⃣ Stability Metrics:');
        if (window.interviewProctoring?.stabilityMetrics) {
            const metrics = window.interviewProctoring.stabilityMetrics;
            const stability = (metrics.successfulChecks / metrics.checks * 100).toFixed(1);
            console.log(`  - Stability: ${stability}% (${metrics.successfulChecks}/${metrics.checks})`);
            console.log('  - Last successful check:', new Date(metrics.lastSuccessfulCheck).toLocaleTimeString());
        } else {
            console.log('  - No stability data available');
        }
        
        console.log('🔬 === DIAGNOSTICS COMPLETE ===');
        
        return {
            browserSupport: {
                getUserMedia: !!navigator.mediaDevices?.getUserMedia,
                audioContext: !!(window.AudioContext || window.webkitAudioContext),
                mediaRecorder: !!window.MediaRecorder
            },
            systemFunctional: result,
            audioLevel: level,
            connectionHealth: window.interviewProctoring?.connectionHealth,
            stabilityMetrics: window.interviewProctoring?.stabilityMetrics
        };
    },
    
    // Show inline diagnostic widget
    showDiagnosticWidget: function() {
        // Remove existing widget if present
        const existingWidget = document.getElementById('audio-diagnostic-widget');
        if (existingWidget) {
            existingWidget.remove();
        }
        
        const widget = document.createElement('div');
        widget.id = 'audio-diagnostic-widget';
        widget.style.cssText = `
            position: fixed;
            top: 100px;
            right: 20px;
            width: 300px;
            background: white;
            border: 2px solid #007bff;
            border-radius: 10px;
            padding: 15px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.3);
            z-index: 10000;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            font-size: 12px;
        `;
        
        widget.innerHTML = `
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                <h4 style="margin: 0; color: #007bff;">🎤 Audio Diagnostics</h4>
                <button onclick="this.parentElement.parentElement.remove()" style="background: none; border: none; font-size: 16px; cursor: pointer;">×</button>
            </div>
            <div id="diagnostic-content">
                <p>Loading diagnostics...</p>
            </div>
            <div style="margin-top: 10px; display: flex; gap: 5px;">
                <button onclick="debugAudio.testActive()" style="padding: 5px 10px; background: #28a745; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 11px;">Test System</button>
                <button onclick="debugAudio.forceActivate()" style="padding: 5px 10px; background: #dc3545; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 11px;">Force Activate</button>
                <button onclick="debugAudio.getLevel()" style="padding: 5px 10px; background: #ffc107; color: black; border: none; border-radius: 3px; cursor: pointer; font-size: 11px;">Check Level</button>
            </div>
        `;
        
        document.body.appendChild(widget);
        
        // Run diagnostics and update content
        setTimeout(() => {
            const results = this.runDiagnostics();
            const content = document.getElementById('diagnostic-content');
            if (content) {
                content.innerHTML = `
                    <div style="line-height: 1.4;">
                        <div><strong>Browser Support:</strong></div>
                        <div style="margin-left: 10px; margin-bottom: 5px;">
                            getUserMedia: ${results.browserSupport.getUserMedia ? '✅' : '❌'}<br>
                            AudioContext: ${results.browserSupport.audioContext ? '✅' : '❌'}<br>
                            MediaRecorder: ${results.browserSupport.mediaRecorder ? '✅' : '❌'}
                        </div>
                        <div><strong>System Status:</strong></div>
                        <div style="margin-left: 10px; margin-bottom: 5px;">
                            Audio System: ${results.systemFunctional ? '✅ Working' : '❌ Not Working'}<br>
                            Audio Level: ${results.audioLevel > 0 ? '✅ Detected' : '❌ None'}
                        </div>
                        <div style="background: #f8f9fa; padding: 8px; border-radius: 4px; margin-top: 8px;">
                            <strong>Quick Actions:</strong><br>
                            • Use buttons below to test<br>
                            • Check browser console for details<br>
                            • Try speaking to test microphone
                        </div>
                    </div>
                `;
            }
        }, 100);
    },
    
    // Show help
    help: function() {
        console.log('🎤 Audio Debug Commands:');
        console.log('  debugAudio.testActive() - Check if audio monitoring is working');
        console.log('  debugAudio.forceActivate() - Try to force audio activation');
        console.log('  debugAudio.testVoice() - Trigger a test voice detection');
        console.log('  debugAudio.getLevel() - Get current audio input level');
        console.log('  debugAudio.runDiagnostics() - Run comprehensive diagnostics');
        console.log('  debugAudio.showDiagnosticWidget() - Show visual diagnostic widget');
        console.log('  debugAudio.help() - Show this help');
        console.log('');
        console.log('💡 Tips:');
        console.log('  - Open browser console (F12) and type: debugAudio.testActive()');
        console.log('  - If audio is not working, try: debugAudio.forceActivate()'); 
        console.log('  - For visual diagnostics: debugAudio.showDiagnosticWidget()');
        console.log('  - Test voice detection with: debugAudio.testVoice()');
    }
};

// Add global function for easy access from HTML buttons
window.showAudioDiagnostics = function() {
    window.debugAudio.showDiagnosticWidget();
};

// Add global function to force audio detection (called from buttons in error messages)
window.forceAudioDetection = function() {
    if (window.interviewProctoring) {
        location.reload();
    } else {
        console.log('❌ No proctoring system available');
    }
};

// Global function to check and fix audio level display
window.checkAudioLevelDisplay = function() {
    console.log('🔍 Checking audio level display...');
    
    if (window.interviewProctoring) {
        const currentLevel = window.interviewProctoring.currentDisplayedLevel || 0;
        console.log(`🔍 Current displayed level: ${(currentLevel * 100).toFixed(1)}%`);
        
        // Force update display
        window.interviewProctoring.updateAudioLevelDisplay(currentLevel);
        
        // Also log current audio context state
        console.log(`🔍 Audio context state: ${window.interviewProctoring.audioContext?.state}`);
        console.log(`🔍 Audio detection enabled: ${window.interviewProctoring.settings.audioDetectionEnabled}`);
        console.log(`🔍 Has audio analyser: ${!!window.interviewProctoring.audioAnalyser}`);
        
        return {
            level: currentLevel,
            percentage: `${(currentLevel * 100).toFixed(1)}%`,
            contextState: window.interviewProctoring.audioContext?.state,
            detectionEnabled: window.interviewProctoring.settings.audioDetectionEnabled,
            hasAnalyser: !!window.interviewProctoring.audioAnalyser
        };
    } else {
        console.log('❌ No proctoring system available');
        return null;
    }
};

// Global function to test and fix audio detection
window.testAudioDetection = function() {
    console.log('🧪 Testing audio detection system...');
    
    if (window.interviewProctoring) {
        const proctoring = window.interviewProctoring;
        
        // First check if audio detection is enabled
        if (!proctoring.settings.audioDetectionEnabled) {
            console.log('❌ Audio detection is disabled');
            return { success: false, reason: 'Audio detection disabled' };
        }
        
        // Check audio context
        if (!proctoring.audioContext) {
            console.log('❌ No audio context found, attempting to initialize...');
            proctoring.initializeAudioMonitoring();
            return { success: false, reason: 'No audio context, initializing...' };
        }
        
        if (proctoring.audioContext.state !== 'running') {
            console.log(`❌ Audio context not running (${proctoring.audioContext.state}), attempting to resume...`);
            proctoring.audioContext.resume().then(() => {
                console.log('✅ Audio context resumed');
            });
            return { success: false, reason: 'Audio context not running, resuming...' };
        }
        
        // Check analyser
        if (!proctoring.audioAnalyser) {
            console.log('❌ No audio analyser found, completing setup...');
            proctoring.completeAudioSetup();
            return { success: false, reason: 'No audio analyser, setting up...' };
        }
        
        // Force a voice detection test
        console.log('🎤 Forcing voice detection test...');
        proctoring.forceAudioTest();
        
        return { 
            success: true, 
            audioContextState: proctoring.audioContext.state,
            hasAnalyser: !!proctoring.audioAnalyser,
            detectionEnabled: proctoring.settings.audioDetectionEnabled
        };
    } else {
        console.log('❌ No proctoring system available');
        return { success: false, reason: 'No proctoring system' };
    }
};

// Force termination function for testing
window.forceInterviewTermination = function() {
    console.log('🔴 FORCING INTERVIEW TERMINATION FOR TESTING...');
    
    if (window.interviewProctoring) {
        const proctoring = window.interviewProctoring;
        
        // Set violation count to threshold
        proctoring.voiceWarningCount = proctoring.settings.voiceWarningThreshold;
        
        // Update the display
        proctoring.updateVoiceViolationCounter();
        
        // Force termination
        proctoring.handleInterviewTermination(
            'Interview terminated by administrator for testing purposes.'
        );
        
        return { success: true, message: 'Interview termination triggered' };
    } else {
        console.log('❌ No proctoring system available');
        return { success: false, reason: 'No proctoring system' };
    }
};

// Force add audio violation for testing
window.forceAudioViolation = function() {
    console.log('🚨 FORCING AUDIO VIOLATION FOR TESTING...');
    
    if (window.interviewProctoring) {
        const proctoring = window.interviewProctoring;
        
        console.log(`Current violation count: ${proctoring.voiceWarningCount}/${proctoring.settings.voiceWarningThreshold}`);
        
        // Force trigger violation
        proctoring.handleBackgroundVoiceViolation();
        
        console.log(`New violation count: ${proctoring.voiceWarningCount}/${proctoring.settings.voiceWarningThreshold}`);
        
        return { 
            success: true, 
            violationCount: proctoring.voiceWarningCount,
            threshold: proctoring.settings.voiceWarningThreshold,
            willTerminate: proctoring.voiceWarningCount >= proctoring.settings.voiceWarningThreshold
        };
    } else {
        console.log('❌ No proctoring system available');
        return { success: false, reason: 'No proctoring system' };
    }
};

// Check violation system status
window.checkViolationStatus = function() {
    console.log('📊 CHECKING VIOLATION SYSTEM STATUS...');
    
    if (window.interviewProctoring) {
        const proctoring = window.interviewProctoring;
        
        const status = {
            voiceWarningCount: proctoring.voiceWarningCount || 0,
            threshold: proctoring.settings.voiceWarningThreshold,
            isTerminated: proctoring.isTerminated || false,
            isActive: proctoring.isActive,
            audioDetectionEnabled: proctoring.settings.audioDetectionEnabled,
            hasAudioAnalyser: !!proctoring.audioAnalyser,
            audioContextState: proctoring.audioContext?.state
        };
        
        console.log('📋 System Status:', status);
        
        // Check UI elements
        const voiceCountElement = document.getElementById('voice-violation-count');
        const visualCountElement = document.getElementById('visual-violation-count');
        
        console.log('🎨 UI Elements:');
        console.log('  Voice count element:', voiceCountElement ? voiceCountElement.textContent : 'Not found');
        console.log('  Visual count element:', visualCountElement ? visualCountElement.textContent : 'Not found');
        
        return status;
    } else {
        console.log('❌ No proctoring system available');
        return { success: false, reason: 'No proctoring system' };
    }
};

// Quick audio system diagnosis function
window.quickAudioDiagnosis = function() {
    console.log('🔍 === QUICK AUDIO DIAGNOSIS ===');
    
    if (!window.interviewProctoring) {
        console.log('❌ No proctoring system found');
        return { error: 'No proctoring system' };
    }
    
    const p = window.interviewProctoring;
    const diagnosis = {
        audioDetectionEnabled: p.settings.audioDetectionEnabled,
        audioContext: p.audioContext ? p.audioContext.state : 'None',
        audioAnalyser: !!p.audioAnalyser,
        audioStream: !!p.stream,
        suppressWarnings: p.settings.suppressAudioWarnings,
        healthChecksDisabled: p.settings.audioHealthCheckEnabled === false,
        streamHealthDisabled: p.settings.audioStreamHealthMonitoring === false,
        autoRecoveryDisabled: p.settings.autoRecoveryEnabled === false,
        currentAudioLevel: p.currentDisplayedLevel || 0,
        violationCount: p.voiceWarningCount || 0
    };
    
    console.log('📊 System Status:', diagnosis);
    
    // Quick fix recommendations
    const recommendations = [];
    if (!diagnosis.audioDetectionEnabled) {
        recommendations.push('Enable audio detection');
    }
    if (diagnosis.audioContext !== 'running') {
        recommendations.push('Audio context needs activation (user interaction required)');
    }
    if (!diagnosis.audioAnalyser) {
        recommendations.push('Audio analyser not initialized');
    }
    if (!diagnosis.suppressWarnings) {
        recommendations.push('Warning suppression not active');
    }
    
    if (recommendations.length > 0) {
        console.log('💡 Recommendations:', recommendations);
    } else {
        console.log('✅ System appears to be configured correctly');
    }
    
    console.log('🔍 === DIAGNOSIS COMPLETE ===');
    return { diagnosis, recommendations };
};

