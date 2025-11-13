class SimpleRecorder {
    constructor(sessionId) {
        this.sessionId = sessionId;
        this.mediaRecorder = null;
        this.recordedChunks = [];
        this.stream = null;
        this.combinedStream = null;
        this.screenStream = null;
        this.cameraStream = null;
        this.isRecording = false;
        
        console.log(`🎥 Simple recorder initialized for session ${sessionId}`);
        this.checkBrowserSupport();
    }

    // Check browser support for required APIs
    checkBrowserSupport() {
        const support = {
            getUserMedia: !!navigator.mediaDevices?.getUserMedia,
            getDisplayMedia: !!navigator.mediaDevices?.getDisplayMedia,
            mediaRecorder: !!window.MediaRecorder,
            canvas: !!document.createElement('canvas').getContext,
            audioContext: !!window.AudioContext || !!window.webkitAudioContext
        };
        
        console.log('🔍 Browser Support Check:');
        Object.entries(support).forEach(([feature, supported]) => {
            console.log(`   ${feature}: ${supported ? '✅' : '❌'}`);
        });
        
        const allSupported = Object.values(support).every(s => s);
        
        if (!allSupported) {
            console.warn('⚠️ Some recording features may not be available in this browser');
            if (this.showMessage) {
                this.showMessage('⚠️ Some recording features may not be available in this browser');
            }
        } else {
            console.log('✅ All recording features supported');
        }
        
        return support;
    }

    // Start browser recording (sends to Python backend)
    async startRecording() {
        if (this.isRecording) {
            console.log('⚠️ Recording already in progress');
            return true;
        }
        
        try {
            // Get screen sharing, camera and microphone access
            console.log('🎬 Starting unified recording system...');
            
            // Get screen share stream (this will prompt once)
            console.log('📺 Requesting screen sharing access...');
            const screenStream = await navigator.mediaDevices.getDisplayMedia({
                video: { 
                    width: { ideal: 1920 },
                    height: { ideal: 1080 },
                    frameRate: { ideal: 30 }
                },
                audio: {
                    echoCancellation: false,
                    noiseSuppression: false,
                    sampleRate: 44100
                }
            });
            
            console.log('✅ Screen sharing permission granted');
            
            // Try to reuse existing camera stream from proctoring system to avoid double prompt
            let webcamStream;
            if (window.interviewProctoring && window.interviewProctoring.stream) {
                console.log('📷 Reusing existing camera stream from proctoring system...');
                webcamStream = window.interviewProctoring.stream;
                console.log('✅ Reused existing camera stream');
            } else {
                // Get webcam stream (this will prompt for camera/mic)
                console.log('📷 Requesting camera and microphone access...');
                webcamStream = await navigator.mediaDevices.getUserMedia({
                    video: { 
                        width: { ideal: 640 },
                        height: { ideal: 480 }
                    },
                    audio: {
                        echoCancellation: true,
                        noiseSuppression: true,
                        sampleRate: 44100
                    }
                });
                console.log('✅ Camera and microphone permission granted');
            }
            
            console.log('✅ All media streams acquired successfully');
            
            // Combine streams for picture-in-picture recording
            this.combinedStream = await this.createCombinedStream(screenStream, webcamStream);
            
            // Find supported MIME type
            const mimeTypes = [
                'video/webm;codecs=vp9,opus',
                'video/webm;codecs=vp8,opus', 
                'video/webm;codecs=h264,opus',
                'video/webm'
            ];
            
            let selectedMimeType = 'video/webm';
            for (const mimeType of mimeTypes) {
                if (MediaRecorder.isTypeSupported(mimeType)) {
                    selectedMimeType = mimeType;
                    console.log(`📼 Using MIME type: ${selectedMimeType}`);
                    break;
                }
            }
            
            // Setup MediaRecorder with combined stream
            this.mediaRecorder = new MediaRecorder(this.combinedStream, {
                mimeType: selectedMimeType,
                videoBitsPerSecond: 2500000, // 2.5 Mbps for stability
                audioBitsPerSecond: 128000   // 128 kbps for audio
            });
            
            // Handle recorded data
            this.mediaRecorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    this.recordedChunks.push(event.data);
                    console.log(`📦 Recorded chunk: ${(event.data.size / 1024).toFixed(2)} KB (Total: ${this.recordedChunks.length})`);
                }
            };
            
            this.mediaRecorder.onerror = (event) => {
                console.error('❌ MediaRecorder error:', event.error);
            };
            
            this.mediaRecorder.onstart = () => {
                console.log('▶️ MediaRecorder started successfully');
            };
            
            // Start recording
            this.mediaRecorder.start(1000); // Record in 1-second chunks
            
            console.log('📼 MediaRecorder started, now contacting Python backend...');
            
            // Tell Python backend recording started
            const response = await this.callPythonBackend('start_recording', {});
            
            if (response.success) {
                this.isRecording = true; // Only set to true if backend confirms success
                console.log('✅ Recording confirmed by backend');
                this.showMessage('Recording started successfully');
                return true;
            } else {
                console.error('❌ Backend failed to start recording:', response.message);
                // Stop the MediaRecorder if backend failed
                if (this.mediaRecorder && this.mediaRecorder.state === 'recording') {
                    this.mediaRecorder.stop();
                }
                this.showMessage(`Recording failed: ${response.message}`);
                return false;
            }
            
        } catch (error) {
            console.error('❌ Error starting recording:', error);
            
            // Ensure recording state is reset on error
            this.isRecording = false;
            
            let errorMessage = 'Failed to start recording. ';
            
            if (error.name === 'NotAllowedError') {
                errorMessage += 'Please allow camera, microphone, and screen sharing permissions.';
            } else if (error.name === 'NotFoundError') {
                errorMessage += 'Camera or microphone not found.';
            } else if (error.name === 'NotSupportedError') {
                errorMessage += 'Recording not supported in this browser. Please use Chrome, Firefox, or Edge.';
            } else if (error.name === 'NotReadableError') {
                errorMessage += 'Camera or microphone is being used by another application.';
            } else if (error.name === 'AbortError') {
                errorMessage += 'Recording was cancelled by user.';
            } else {
                errorMessage += `Error: ${error.message}`;
            }
            
            console.error('📝 Recording error details:', {
                name: error.name,
                message: error.message,
                isRecording: this.isRecording,
                mediaRecorderState: this.mediaRecorder?.state || 'not created'
            });
            
            this.showMessage(errorMessage);
            return false;
        }
    }

    // Create combined stream with screen share + webcam overlay
    async createCombinedStream(screenStream, webcamStream) {
        try {
            // Create canvas for combining video streams
            const canvas = document.createElement('canvas');
            const ctx = canvas.getContext('2d');
            
            // Set canvas size to screen resolution
            canvas.width = 1920;
            canvas.height = 1080;
            
            // Create video elements for both streams
            const screenVideo = document.createElement('video');
            const webcamVideo = document.createElement('video');
            
            screenVideo.srcObject = screenStream;
            webcamVideo.srcObject = webcamStream;
            
            screenVideo.muted = true;
            webcamVideo.muted = true;
            
            await screenVideo.play();
            await webcamVideo.play();
            
            // Store references for cleanup
            this.screenVideo = screenVideo;
            this.webcamVideo = webcamVideo;
            this.canvas = canvas;
            this.canvasStream = null;
            
            // Function to draw combined frame
            const drawFrame = () => {
                // Clear canvas
                ctx.clearRect(0, 0, canvas.width, canvas.height);
                
                // Draw screen share (full background)
                if (screenVideo.videoWidth > 0) {
                    ctx.drawImage(screenVideo, 0, 0, canvas.width, canvas.height);
                }
                
                // Draw webcam overlay (picture-in-picture in top-right corner)
                const webcamWidth = 300;
                const webcamHeight = 225;
                const webcamX = canvas.width - webcamWidth - 20;
                const webcamY = 20;
                
                if (webcamVideo.videoWidth > 0) {
                    // Add border for webcam
                    ctx.fillStyle = '#ffffff';
                    ctx.fillRect(webcamX - 5, webcamY - 5, webcamWidth + 10, webcamHeight + 10);
                    
                    // Draw webcam feed
                    ctx.drawImage(webcamVideo, webcamX, webcamY, webcamWidth, webcamHeight);
                    
                    // Add label
                    ctx.fillStyle = '#000000';
                    ctx.font = '14px Arial';
                    ctx.fillText('Interview Candidate', webcamX, webcamY + webcamHeight + 20);
                }
                
                // Add timestamp
                const timestamp = new Date().toLocaleTimeString();
                ctx.fillStyle = '#ffffff';
                ctx.fillRect(10, 10, 200, 30);
                ctx.fillStyle = '#000000';
                ctx.font = '16px Arial';
                ctx.fillText(`Recording: ${timestamp}`, 20, 30);
                
                requestAnimationFrame(drawFrame);
            };
            
            // Start drawing frames
            drawFrame();
            
            // Create stream from canvas
            this.canvasStream = canvas.captureStream(30); // 30 FPS
            
            // Combine audio from both sources
            const audioContext = new AudioContext();
            const destination = audioContext.createMediaStreamDestination();
            
            // Add screen audio if available
            if (screenStream.getAudioTracks().length > 0) {
                const screenAudio = audioContext.createMediaStreamSource(screenStream);
                screenAudio.connect(destination);
            }
            
            // Add microphone audio
            if (webcamStream.getAudioTracks().length > 0) {
                const micAudio = audioContext.createMediaStreamSource(webcamStream);
                micAudio.connect(destination);
            }
            
            // Combine video from canvas with combined audio
            const combinedStream = new MediaStream();
            
            // Add video track from canvas
            this.canvasStream.getVideoTracks().forEach(track => {
                combinedStream.addTrack(track);
            });
            
            // Add combined audio track
            destination.stream.getAudioTracks().forEach(track => {
                combinedStream.addTrack(track);
            });
            
            // Store audio context for cleanup
            this.audioContext = audioContext;
            
            console.log('✅ Combined screen + webcam stream created');
            this.showMessage('Screen sharing and camera combined successfully');

            if (!this.isRecording && window.pendingRecordingStart) {
                console.log(`🚀 Pending recording start detected (${window.pendingRecordingStart}) - starting now`);
                queueMicrotask(() => {
                    const trigger = window.pendingRecordingStart;
                    window.pendingRecordingStart = null;
                    if (typeof queueRecordingStart === 'function') {
                        queueRecordingStart(`auto-${trigger}`);
                    }
                });
            }
            
            return combinedStream;
            
        } catch (error) {
            console.error('Error creating combined stream:', error);
            this.showMessage('Failed to combine screen and camera streams');
            throw error;
        }
    }

    // Stop browser recording (sends to Python backend)
    async stopRecording() {
        try {
            console.log('Stopping recording and saving video...');
            
            // Stop media recorder
            if (this.mediaRecorder && this.mediaRecorder.state === 'recording') {
                // Wait for the final data chunk
                const recordingStopped = new Promise((resolve) => {
                    this.mediaRecorder.onstop = resolve;
                });
                
                this.mediaRecorder.stop();
                await recordingStopped;
            }
            
            // Create final video blob from recorded chunks
            if (this.recordedChunks && this.recordedChunks.length > 0) {
                const videoBlob = new Blob(this.recordedChunks, { 
                    type: 'video/webm' 
                });
                
                console.log(`Created video blob: ${(videoBlob.size / 1024 / 1024).toFixed(2)} MB`);
                
                // Upload the actual video file to server
                await this.uploadVideoFile(videoBlob);
                
                // Optionally save locally for user download
                this.downloadVideoFile(videoBlob);
            }
            
            // Clean up streams and resources
            this.cleanup();
            
            // Tell Python backend recording stopped
            const response = await this.callPythonBackend('stop_recording', {});
            
            if (response.success) {
                this.showMessage('Recording stopped and video saved successfully');
                return true;
            } else {
                this.showMessage(`Error: ${response.message}`);
                return false;
            }
            
        } catch (error) {
            console.error('Error stopping recording:', error);
            this.showMessage('Error stopping recording');
            return false;
        }
    }

    // Upload video file to server
    async uploadVideoFile(videoBlob) {
        try {
            console.log('Uploading video file to server...');
            
            const formData = new FormData();
            const filename = `interview_recording_${this.sessionId}_${Date.now()}.webm`;
            formData.append('video_file', videoBlob, filename);
            formData.append('session_id', this.sessionId);
            
            const response = await fetch('/api/video/upload/', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]')?.value || ''
                },
                body: formData
            });
            
            const result = await response.json();
            
            if (result.success) {
                console.log('✅ Video uploaded successfully:', result.file_path);
                this.showMessage('Video uploaded to server successfully');
            } else {
                console.error('Failed to upload video:', result.message);
                this.showMessage('Failed to upload video to server');
            }
            
        } catch (error) {
            console.error('Error uploading video:', error);
            this.showMessage('Error uploading video file');
        }
    }

    // Download video file for user
    downloadVideoFile(videoBlob) {
        try {
            const url = URL.createObjectURL(videoBlob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `interview_recording_session_${this.sessionId}_${new Date().toISOString().slice(0,19).replace(/:/g, '-')}.webm`;
            
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            
            URL.revokeObjectURL(url);
            
            this.showMessage('Video file downloaded to your device');
            console.log('✅ Video file downloaded locally');
            
        } catch (error) {
            console.error('Error downloading video:', error);
        }
    }

    // Clean up resources
    cleanup() {
        try {
            // Stop all video elements
            if (this.screenVideo) {
                this.screenVideo.pause();
                this.screenVideo.srcObject = null;
            }
            
            if (this.webcamVideo) {
                this.webcamVideo.pause();
                this.webcamVideo.srcObject = null;
            }
            
            // Stop canvas stream
            if (this.canvasStream) {
                this.canvasStream.getTracks().forEach(track => track.stop());
            }
            
            // Close audio context
            if (this.audioContext) {
                this.audioContext.close();
            }
            
            // Stop combined stream
            if (this.combinedStream) {
                this.combinedStream.getTracks().forEach(track => track.stop());
            }
            
            console.log('✅ All recording resources cleaned up');
            
        } catch (error) {
            console.error('Error cleaning up resources:', error);
        }
    }

    // Start voice question (Python backend handles logic)
    async startVoiceQuestion(questionId, questionText) {
        try {
            const response = await this.callPythonBackend('start_voice_question', {
                question_id: questionId,
                question_text: questionText
            });
            
            if (response.success) {
                this.showMessage(`Voice question ${questionId} started`);
                return response;
            } else {
                this.showMessage(`Error: ${response.message}`);
                return response;
            }
            
        } catch (error) {
            console.error('Error starting voice question:', error);
            this.showMessage('Error starting voice question');
            return { success: false, message: error.message };
        }
    }

    // End voice question (Python backend handles logic)
    async endVoiceQuestion() {
        try {
            const response = await this.callPythonBackend('end_voice_question', {});
            
            if (response.success) {
                this.showMessage('Voice question ended');
                return response;
            } else {
                this.showMessage(`Error: ${response.message}`);
                return response;
            }
            
        } catch (error) {
            console.error('Error ending voice question:', error);
            this.showMessage('Error ending voice question');
            return { success: false, message: error.message };
        }
    }

    // Process voice answer (Python backend handles AI processing)
    async processVoiceAnswer(questionId) {
        try {
            this.showMessage('Processing voice answer with AI...');
            
            const response = await this.callPythonBackend('process_voice_answer', {
                question_id: questionId
            });
            
            if (response.success) {
                this.showMessage('Voice answer processed successfully');
                this.displayAIEvaluation(response.evaluation);
                return response;
            } else {
                this.showMessage(`Error: ${response.message}`);
                return response;
            }
            
        } catch (error) {
            console.error('Error processing voice answer:', error);
            this.showMessage('Error processing voice answer');
            return { success: false, message: error.message };
        }
    }

    // Get recording status (Python backend provides all info)
    async getRecordingStatus() {
        try {
            const response = await this.callPythonBackend('get_status', {});
            
            if (response.success) {
                this.updateStatusDisplay(response.status);
                return response;
            } else {
                console.error('Error getting status:', response.message);
                return response;
            }
            
        } catch (error) {
            console.error('Error getting recording status:', error);
            return { success: false, message: error.message };
        }
    }

    // Call Python backend (simple AJAX request)
    async callPythonBackend(action, data) {
        try {
            const requestData = {
                action: action,
                session_id: this.sessionId,
                ...data
            };
            
            const response = await fetch('/api/python-recording/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]')?.value || ''
                },
                body: JSON.stringify(requestData)
            });
            
            const result = await response.json();
            return result;
            
        } catch (error) {
            console.error('Error calling Python backend:', error);
            return { success: false, message: error.message };
        }
    }

    // Display AI evaluation results
    displayAIEvaluation(evaluation) {
        const evalDiv = document.getElementById('ai-evaluation');
        if (evalDiv && evaluation) {
            evalDiv.innerHTML = `
                <div class="evaluation-results">
                    <h3>AI Evaluation Results</h3>
                    <p><strong>Score:</strong> ${evaluation.score}/100</p>
                    <p><strong>Transcription:</strong> ${evaluation.transcription}</p>
                    <p><strong>Feedback:</strong> ${evaluation.feedback}</p>
                    <div class="strengths">
                        <strong>Strengths:</strong>
                        <ul>
                            ${evaluation.strengths.map(s => `<li>${s}</li>`).join('')}
                        </ul>
                    </div>
                    <div class="improvements">
                        <strong>Areas for Improvement:</strong>
                        <ul>
                            ${evaluation.improvements.map(i => `<li>${i}</li>`).join('')}
                        </ul>
                    </div>
                </div>
            `;
        }
    }

    // Update status display
    updateStatusDisplay(status) {
        const statusDiv = document.getElementById('recording-status');
        if (statusDiv && status) {
            statusDiv.innerHTML = `
                <div class="status-info">
                    <p>Recording Active: ${status.recording_active ? 'Yes' : 'No'}</p>
                    <p>Voice Question Active: ${status.voice_question_active ? 'Yes' : 'No'}</p>
                    <p>Duration: ${Math.floor(status.current_duration)} seconds</p>
                    <p>Voice Questions: ${status.voice_questions_count}</p>
                    <p>Proctoring Events: ${status.proctoring_events_count}</p>
                </div>
            `;
        }
    }

    // Show message to user
    showMessage(message) {
        console.log(message);
        
        const messageDiv = document.getElementById('recording-messages');
        if (messageDiv) {
            const timestamp = new Date().toLocaleTimeString();
            messageDiv.innerHTML = `
                <div class="message">
                    <span class="timestamp">[${timestamp}]</span>
                    <span class="text">${message}</span>
                </div>
            ` + messageDiv.innerHTML;
        }
    }
}

// Simple functions for easy use (calls Python backend)
let globalRecorder = null;

function initializeRecorder(sessionId) {
    if (!sessionId) {
        console.warn('SimpleRecorder initialization skipped: no session ID provided');
        return null;
    }

    if (globalRecorder && globalRecorder.sessionId === sessionId) {
        return globalRecorder;
    }

    globalRecorder = new SimpleRecorder(sessionId);
    window.globalRecorder = globalRecorder;
    return globalRecorder;
}

window.initializeRecorder = initializeRecorder;

function getRecorderSnapshot() {
    if (globalRecorder) {
        return {
            isRecording: globalRecorder.isRecording || false,
            sessionId: globalRecorder.sessionId,
            recordedChunks: globalRecorder.recordedChunks ? globalRecorder.recordedChunks.length : 0,
            hasScreenStream: !!globalRecorder.screenStream,
            hasCameraStream: !!globalRecorder.cameraStream,
            mediaRecorderState: globalRecorder.mediaRecorder ? globalRecorder.mediaRecorder.state : 'inactive'
        };
    }
    return { isRecording: false, error: 'No recorder found' };
}

if (typeof window.getRecorderSnapshot !== 'function') {
    window.getRecorderSnapshot = getRecorderSnapshot;
}

async function getRecordingStatusFromBackend() {
    if (globalRecorder) {
        return await globalRecorder.getRecordingStatus();
    }
    return { success: false, message: 'Recorder not initialized' };
}

if (typeof window.startInterviewRecording !== 'function') {
    window.startInterviewRecording = async function() {
        if (globalRecorder) {
            return await globalRecorder.startRecording();
        }
        return { success: false, message: 'Recorder not initialized' };
    };
}

if (typeof window.stopInterviewRecording !== 'function') {
    window.stopInterviewRecording = async function() {
        if (globalRecorder) {
            return await globalRecorder.stopRecording();
        }
        return { success: false, message: 'Recorder not initialized' };
    };
}

if (typeof window.getRecordingStatus !== 'function') {
    window.getRecordingStatus = getRecordingStatusFromBackend;
}

if (typeof window.startVoiceQuestion !== 'function') {
    window.startVoiceQuestion = async function(questionId, questionText) {
        if (globalRecorder) {
            return await globalRecorder.startVoiceQuestion(questionId, questionText);
        }
        return { success: false, message: 'Recorder not initialized' };
    };
}

if (typeof window.endVoiceQuestion !== 'function') {
    window.endVoiceQuestion = async function() {
        if (globalRecorder) {
            return await globalRecorder.endVoiceQuestion();
        }
        return { success: false, message: 'Recorder not initialized' };
    };
}

if (typeof window.processVoiceAnswer !== 'function') {
    window.processVoiceAnswer = async function(questionId) {
        if (globalRecorder) {
            return await globalRecorder.processVoiceAnswer(questionId);
        }
        return { success: false, message: 'Recorder not initialized' };
    };
}

// Auto-initialize when page loads
document.addEventListener('DOMContentLoaded', function() {
    const sessionElement = document.querySelector('[data-session-id]');
    const sessionId = sessionElement?.getAttribute('data-session-id')?.trim() || document.body.getAttribute('data-session-id');

    if (!sessionId) {
        console.warn('SimpleRecorder auto-init skipped: data-session-id attribute not found');
        return;
    }

    if (!globalRecorder) {
        initializeRecorder(sessionId);
        console.log(`Simple Python-backend recorder initialized for session ${sessionId}`);
    }
});