/**
 * Enhanced Interview Recording System
 * Handles continuous video/audio recording throughout interview
 */

class InterviewRecorder {
    constructor(sessionId, options = {}) {
        this.sessionId = sessionId;
        this.options = {
            videoBitrate: 2500000, // 2.5 Mbps
            audioBitrate: 128000,  // 128 kbps
            videoCodec: 'video/webm;codecs=vp9',
            audioCodec: 'audio/webm;codecs=opus',
            ...options
        };
        
        // Recording state
        this.isRecording = false;
        this.mediaRecorder = null;
        this.recordedChunks = [];
        this.audioChunks = [];
        this.stream = null;
        this.audioStream = null;
        
        // Voice question tracking
        this.currentVoiceQuestion = null;
        this.voiceQuestionStartTime = null;
        this.recordingStartTime = null;
        
        // UI elements
        this.videoPreview = null;
        this.recordingIndicator = null;
        this.statusDisplay = null;
        
        this.init();
    }
    
    async init() {
        console.log('Initializing enhanced interview recorder...');
        
        try {
            // Create UI elements
            this.createRecorderUI();
            
            // Request permissions
            await this.requestMediaPermissions();
            
            // Initialize recording
            await this.setupRecording();
            
            console.log('Interview recorder initialized successfully');
            
        } catch (error) {
            console.error('Failed to initialize recorder:', error);
            this.showError('Failed to initialize recording system: ' + error.message);
        }
    }
    
    async requestMediaPermissions() {
        console.log('Requesting media permissions...');
        
        try {
            // Request both video and audio permissions
            this.stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 1280 },
                    height: { ideal: 720 },
                    frameRate: { ideal: 30 }
                },
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    sampleRate: 44100,
                    channelCount: 2
                }
            });
            
            // Set up video preview
            if (this.videoPreview) {
                this.videoPreview.srcObject = this.stream;
                this.videoPreview.muted = true; // Prevent feedback
            }
            
            console.log('Media permissions granted');
            return true;
            
        } catch (error) {
            console.error('Media permission denied:', error);
            throw new Error('Camera and microphone access required for interview recording');
        }
    }
    
    async setupRecording() {
        if (!this.stream) {
            throw new Error('Media stream not available');
        }
        
        try {
            // Check MediaRecorder support
            const mimeType = this.getSupportedMimeType();
            
            // Create MediaRecorder for combined video/audio
            this.mediaRecorder = new MediaRecorder(this.stream, {
                mimeType: mimeType,
                videoBitsPerSecond: this.options.videoBitrate,
                audioBitsPerSecond: this.options.audioBitrate
            });
            
            // Set up event handlers
            this.mediaRecorder.ondataavailable = (event) => {
                if (event.data && event.data.size > 0) {
                    this.recordedChunks.push(event.data);
                }
            };
            
            this.mediaRecorder.onstop = () => {
                this.handleRecordingComplete();
            };
            
            this.mediaRecorder.onstart = () => {
                console.log('Recording started');
                this.updateRecordingStatus('Recording...');
            };
            
            this.mediaRecorder.onerror = (error) => {
                console.error('MediaRecorder error:', error);
                this.showError('Recording error: ' + error.message);
            };
            
            console.log('Recording setup complete');
            
        } catch (error) {
            console.error('Failed to setup recording:', error);
            throw error;
        }
    }
    
    getSupportedMimeType() {
        const types = [
            'video/webm;codecs=vp9,opus',
            'video/webm;codecs=vp8,opus',
            'video/webm;codecs=h264,opus',
            'video/webm'
        ];
        
        for (const type of types) {
            if (MediaRecorder.isTypeSupported(type)) {
                console.log('Using MIME type:', type);
                return type;
            }
        }
        
        throw new Error('No supported video recording format found');
    }
    
    async startRecording() {
        if (this.isRecording) {
            console.log('Recording already in progress');
            return;
        }
        
        try {
            // Clear previous chunks
            this.recordedChunks = [];
            this.recordingStartTime = new Date();
            
            // Start recording
            this.mediaRecorder.start(1000); // Collect data every second
            this.isRecording = true;
            
            // Notify backend
            await this.notifyRecordingStart();
            
            // Start recording indicator animation
            this.showRecordingIndicator(true);
            
            console.log('Interview recording started');
            
        } catch (error) {
            console.error('Failed to start recording:', error);
            this.showError('Failed to start recording: ' + error.message);
        }
    }
    
    async stopRecording() {
        if (!this.isRecording) {
            console.log('No recording in progress');
            return;
        }
        
        try {
            // Stop MediaRecorder
            this.mediaRecorder.stop();
            this.isRecording = false;
            
            // Stop recording indicator
            this.showRecordingIndicator(false);
            
            // Notify backend
            await this.notifyRecordingStop();
            
            console.log('Interview recording stopped');
            
        } catch (error) {
            console.error('Failed to stop recording:', error);
            this.showError('Failed to stop recording: ' + error.message);
        }
    }
    
    async startVoiceQuestion(questionId, questionText) {
        console.log(`Starting voice question ${questionId}: ${questionText}`);
        
        try {
            this.currentVoiceQuestion = {
                id: questionId,
                text: questionText,
                startTime: new Date()
            };
            
            this.voiceQuestionStartTime = new Date();
            
            // Notify backend about voice question start
            const response = await fetch('/api/recording/voice-question/start/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId,
                    question_id: questionId,
                    question_text: questionText,
                    timestamp: this.voiceQuestionStartTime.toISOString()
                })
            });
            
            if (!response.ok) {
                throw new Error('Failed to mark voice question start');
            }
            
            // Update UI to show voice recording
            this.showVoiceQuestionIndicator(questionText);
            
        } catch (error) {
            console.error('Failed to start voice question:', error);
            this.showError('Failed to start voice question: ' + error.message);
        }
    }
    
    async endVoiceQuestion() {
        if (!this.currentVoiceQuestion) {
            console.log('No voice question in progress');
            return;
        }
        
        try {
            const questionId = this.currentVoiceQuestion.id;
            const endTime = new Date();
            
            // Notify backend about voice question end
            const response = await fetch('/api/recording/voice-question/end/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId,
                    question_id: questionId,
                    timestamp: endTime.toISOString()
                })
            });
            
            if (!response.ok) {
                throw new Error('Failed to mark voice question end');
            }
            
            console.log(`Ended voice question ${questionId}`);
            
            // Process the voice answer
            await this.processVoiceAnswer(questionId);
            
            // Clear current voice question
            this.currentVoiceQuestion = null;
            this.voiceQuestionStartTime = null;
            
            // Update UI
            this.hideVoiceQuestionIndicator();
            
        } catch (error) {
            console.error('Failed to end voice question:', error);
            this.showError('Failed to end voice question: ' + error.message);
        }
    }
    
    async processVoiceAnswer(questionId) {
        console.log(`Processing voice answer for question ${questionId}`);
        
        try {
            // Show processing indicator
            this.showProcessingIndicator('Processing voice answer...');
            
            const response = await fetch('/api/recording/voice-question/process/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId,
                    question_id: questionId
                })
            });
            
            if (!response.ok) {
                throw new Error('Failed to process voice answer');
            }
            
            const result = await response.json();
            console.log('Voice answer processed:', result);
            
            // Hide processing indicator
            this.hideProcessingIndicator();
            
            return result;
            
        } catch (error) {
            console.error('Failed to process voice answer:', error);
            this.hideProcessingIndicator();
            throw error;
        }
    }
    
    async handleRecordingComplete() {
        console.log('Recording complete, processing...');
        
        try {
            if (this.recordedChunks.length === 0) {
                console.log('No recording data available');
                return;
            }
            
            // Create blob from recorded chunks
            const mimeType = this.mediaRecorder.mimeType;
            const recordingBlob = new Blob(this.recordedChunks, { type: mimeType });
            
            // Upload the recording
            await this.uploadRecording(recordingBlob);
            
        } catch (error) {
            console.error('Failed to process recording:', error);
            this.showError('Failed to process recording: ' + error.message);
        }
    }
    
    async uploadRecording(recordingBlob) {
        console.log('Uploading recording...');
        
        try {
            const formData = new FormData();
            formData.append('session_id', this.sessionId);
            formData.append('recording', recordingBlob, `interview_${this.sessionId}_${Date.now()}.webm`);
            formData.append('duration', (Date.now() - this.recordingStartTime.getTime()) / 1000);
            
            const response = await fetch('/api/recording/upload/', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: formData
            });
            
            if (!response.ok) {
                throw new Error('Failed to upload recording');
            }
            
            const result = await response.json();
            console.log('Recording uploaded successfully:', result);
            
        } catch (error) {
            console.error('Failed to upload recording:', error);
            throw error;
        }
    }
    
    async notifyRecordingStart() {
        try {
            const response = await fetch('/api/recording/start/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId,
                    timestamp: this.recordingStartTime.toISOString()
                })
            });
            
            if (!response.ok) {
                throw new Error('Failed to notify recording start');
            }
            
        } catch (error) {
            console.error('Failed to notify recording start:', error);
        }
    }
    
    async notifyRecordingStop() {
        try {
            const response = await fetch('/api/recording/stop/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId,
                    timestamp: new Date().toISOString()
                })
            });
            
            if (!response.ok) {
                throw new Error('Failed to notify recording stop');
            }
            
        } catch (error) {
            console.error('Failed to notify recording stop:', error);
        }
    }
    
    createRecorderUI() {
        // Create recording status container
        const container = document.createElement('div');
        container.id = 'recording-status-container';
        container.style.cssText = `
            position: fixed;
            top: 10px;
            right: 10px;
            z-index: 1000;
            background: rgba(0, 0, 0, 0.8);
            color: white;
            padding: 10px;
            border-radius: 8px;
            font-family: monospace;
            font-size: 12px;
            min-width: 200px;
        `;
        
        // Recording indicator
        this.recordingIndicator = document.createElement('div');
        this.recordingIndicator.style.cssText = `
            display: none;
            align-items: center;
            margin-bottom: 5px;
        `;
        this.recordingIndicator.innerHTML = `
            <span style="
                width: 12px; 
                height: 12px; 
                background: #ff0000; 
                border-radius: 50%; 
                display: inline-block; 
                margin-right: 8px;
                animation: pulse 1s infinite;
            "></span>
            <span>Recording Interview</span>
        `;
        
        // Status display
        this.statusDisplay = document.createElement('div');
        this.statusDisplay.textContent = 'Initializing...';
        
        // Voice question indicator
        this.voiceIndicator = document.createElement('div');
        this.voiceIndicator.style.cssText = `
            display: none;
            background: #007bff;
            color: white;
            padding: 5px;
            border-radius: 4px;
            margin-top: 5px;
            font-size: 11px;
        `;
        
        // Processing indicator
        this.processingIndicator = document.createElement('div');
        this.processingIndicator.style.cssText = `
            display: none;
            background: #ffc107;
            color: black;
            padding: 5px;
            border-radius: 4px;
            margin-top: 5px;
            font-size: 11px;
        `;
        
        container.appendChild(this.recordingIndicator);
        container.appendChild(this.statusDisplay);
        container.appendChild(this.voiceIndicator);
        container.appendChild(this.processingIndicator);
        
        document.body.appendChild(container);
        
        // Add CSS animation
        const style = document.createElement('style');
        style.textContent = `
            @keyframes pulse {
                0% { opacity: 1; }
                50% { opacity: 0.5; }
                100% { opacity: 1; }
            }
        `;
        document.head.appendChild(style);
    }
    
    showRecordingIndicator(show) {
        if (this.recordingIndicator) {
            this.recordingIndicator.style.display = show ? 'flex' : 'none';
        }
    }
    
    showVoiceQuestionIndicator(questionText) {
        if (this.voiceIndicator) {
            this.voiceIndicator.style.display = 'block';
            this.voiceIndicator.innerHTML = `🎤 Voice Question: ${questionText.substring(0, 50)}...`;
        }
    }
    
    hideVoiceQuestionIndicator() {
        if (this.voiceIndicator) {
            this.voiceIndicator.style.display = 'none';
        }
    }
    
    showProcessingIndicator(message) {
        if (this.processingIndicator) {
            this.processingIndicator.style.display = 'block';
            this.processingIndicator.textContent = `⏳ ${message}`;
        }
    }
    
    hideProcessingIndicator() {
        if (this.processingIndicator) {
            this.processingIndicator.style.display = 'none';
        }
    }
    
    updateRecordingStatus(status) {
        if (this.statusDisplay) {
            this.statusDisplay.textContent = status;
        }
    }
    
    showError(message) {
        console.error(message);
        alert('Recording Error: ' + message);
    }
    
    getCSRFToken() {
        const cookie = document.cookie
            .split('; ')
            .find(row => row.startsWith('csrftoken='));
        return cookie ? cookie.split('=')[1] : '';
    }
    
    cleanup() {
        // Stop recording if active
        if (this.isRecording) {
            this.stopRecording();
        }
        
        // Stop media tracks
        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
        }
        
        // Remove UI elements
        const container = document.getElementById('recording-status-container');
        if (container) {
            container.remove();
        }
    }
}

// Export for use in interview pages
window.InterviewRecorder = InterviewRecorder;