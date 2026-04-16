// DOM elements
const joinForm = document.getElementById('joinForm');
const userNameInput = document.getElementById('userName');
const roomIdInput = document.getElementById('roomId');
const joinBtn = document.getElementById('joinBtn');
const meetingIdDisplay = document.getElementById('meetingId');
const meetingTimeDisplay = document.getElementById('meetingTime');
const videoContainer = document.getElementById('videoContainer');
const localVideo = document.getElementById('localVideo');
const micBtn = document.getElementById('micBtn');
const videoBtn = document.getElementById('videoBtn');
const endCallBtn = document.getElementById('endCallBtn');
const screenShareBtn = document.getElementById('screenShareBtn');
const chatToggleBtn = document.getElementById('chatToggleBtn');
const messageInput = document.getElementById('messageInput');
const sendBtn = document.getElementById('sendBtn');
const chatMessages = document.getElementById('chatMessages');

// WebRTC variables
let localStream;
let socket;
let rtcPeerConnections = {};
let username;
let roomId;
let mediaConstraints = {
    audio: true,
    video: true
};
let screenShareStream;
let isScreenSharing = false;
let audioEnabled = true;
let videoEnabled = true;
let meetingStartTime;

// ICE servers configuration
const iceServers = {
    iceServers: [
        { urls: "stun:stun.l.google.com:19302" },
        { urls: "stun:stun1.l.google.com:19302" }
    ]
};

// Initialize meeting timer
function startMeetingTimer() {
    meetingStartTime = new Date();
    updateMeetingTime();
    setInterval(updateMeetingTime, 1000);
}

function updateMeetingTime() {
    const now = new Date();
    const diff = now - meetingStartTime;
    
    const hours = Math.floor(diff / 3600000).toString().padStart(2, '0');
    const minutes = Math.floor((diff % 3600000) / 60000).toString().padStart(2, '0');
    const seconds = Math.floor((diff % 60000) / 1000).toString().padStart(2, '0');
    
    meetingTimeDisplay.textContent = `${hours}:${minutes}:${seconds}`;
}

// Join meeting
joinBtn.addEventListener('click', () => {
    username = userNameInput.value || "User" + Math.floor(Math.random() * 1000);
    roomId = roomIdInput.value || generateRoomId();
    
    joinForm.classList.add('hidden');
    meetingIdDisplay.textContent = roomId;
    
    initializeSocket();
    startLocalStream();
    startMeetingTimer();
});

// Generate a random room ID
function generateRoomId() {
    return Math.random().toString(36).substring(2, 7) + "-" + 
           Math.random().toString(36).substring(2, 7) + "-" + 
           Math.random().toString(36).substring(2, 7);
}

// Initialize Socket.IO
function initializeSocket() {
    socket = io.connect('/');
    
    socket.on('connect', () => {
        socket.emit('join', { room: roomId, username: username });
    });
    
    // Handle new user joining
    socket.on('user-joined', data => {
        console.log('User joined:', data.username);
        createPeerConnection(data.socketId, data.username);
        socket.emit('ready', { room: roomId, to: data.socketId });
    });
    
    // Ready to establish connection
    socket.on('ready', data => {
        console.log('User ready:', data.from, data.username);
        createPeerConnection(data.from, data.username);
        createOffer(data.from);
    });
    
    // Handle SDP offer
    socket.on('offer', data => {
        handleOffer(data);
    });
    
    // Handle SDP answer
    socket.on('answer', data => {
        handleAnswer(data);
    });
    
    // Handle ICE candidate
    socket.on('candidate', data => {
        handleCandidate(data);
    });
    
    // Handle user disconnect
    socket.on('user-left', data => {
        handleUserLeft(data.socketId);
    });
    
    // Handle chat messages
    socket.on('chat-message', data => {
        addChatMessage(data.username, data.message);
    });
}

// Start local video stream
async function startLocalStream() {
    try {
        localStream = await navigator.mediaDevices.getUserMedia(mediaConstraints);
        localVideo.srcObject = localStream;
    } catch (error) {
        console.error('Error accessing media devices:', error);
    }
}

// Create RTCPeerConnection
function createPeerConnection(socketId, remoteUsername) {
    rtcPeerConnections[socketId] = new RTCPeerConnection(iceServers);
    
    // Add local tracks to connection
    localStream.getTracks().forEach(track => {
        rtcPeerConnections[socketId].addTrack(track, localStream);
    });
    
    // Handle ICE candidate event
    rtcPeerConnections[socketId].onicecandidate = event => {
        if (event.candidate) {
            socket.emit('candidate', {
                room: roomId,
                to: socketId,
                candidate: event.candidate
            });
        }
    };
    
    // Handle track event to show remote streams
    rtcPeerConnections[socketId].ontrack = event => {
        // Check if remote video already exists
        const remoteVideoId = `remote-video-${socketId}`;
        let remoteVideo = document.getElementById(remoteVideoId);
        
        if (!remoteVideo) {
            const videoBox = document.createElement('div');
            videoBox.className = 'video-box';
            videoBox.id = `video-box-${socketId}`;
            
            remoteVideo = document.createElement('video');
            remoteVideo.className = 'remote-video';
            remoteVideo.id = remoteVideoId;
            remoteVideo.autoplay = true;
            
            const userName = document.createElement('div');
            userName.className = 'user-name';
            userName.textContent = remoteUsername;
            
            videoBox.appendChild(remoteVideo);
            videoBox.appendChild(userName);
            videoContainer.appendChild(videoBox);
        }
        
        remoteVideo.srcObject = event.streams[0];
    };
}

// Create and send offer
async function createOffer(socketId) {
    try {
        const offer = await rtcPeerConnections[socketId].createOffer();
        await rtcPeerConnections[socketId].setLocalDescription(offer);
        
        socket.emit('offer', {
            room: roomId,
            to: socketId,
            sdp: rtcPeerConnections[socketId].localDescription
        });
    } catch (error) {
        console.error('Error creating offer:', error);
    }
}

// Handle incoming offer
async function handleOffer(data) {
    try {
        await rtcPeerConnections[data.from].setRemoteDescription(new RTCSessionDescription(data.sdp));
        const answer = await rtcPeerConnections[data.from].createAnswer();
        await rtcPeerConnections[data.from].setLocalDescription(answer);
        
        socket.emit('answer', {
            room: roomId,
            to: data.from,
            sdp: rtcPeerConnections[data.from].localDescription
        });
    } catch (error) {
        console.error('Error handling offer:', error);
    }
}

// Handle incoming answer
async function handleAnswer(data) {
    try {
        await rtcPeerConnections[data.from].setRemoteDescription(new RTCSessionDescription(data.sdp));
    } catch (error) {
        console.error('Error handling answer:', error);
    }
}

// Handle incoming ICE candidate
function handleCandidate(data) {
    try {
        const candidate = new RTCIceCandidate(data.candidate);
        rtcPeerConnections[data.from].addIceCandidate(candidate);
    } catch (error) {
        console.error('Error handling ICE candidate:', error);
    }
}

// Handle user disconnection
function handleUserLeft(socketId) {
    // Close peer connection
    if (rtcPeerConnections[socketId]) {
        rtcPeerConnections[socketId].close();
        delete rtcPeerConnections[socketId];
    }
    
    // Remove video element
    const videoBox = document.getElementById(`video-box-${socketId}`);
    if (videoBox) {
        videoBox.remove();
    }
}

// Toggle microphone
micBtn.addEventListener('click', () => {
    audioEnabled = !audioEnabled;
    localStream.getAudioTracks().forEach(track => {
        track.enabled = audioEnabled;
    });
    
    micBtn.style.backgroundColor = audioEnabled ? '#3c4043' : '#ea4335';
});

// Toggle video
videoBtn.addEventListener('click', () => {
    videoEnabled = !videoEnabled;
    localStream.getVideoTracks().forEach(track => {
        track.enabled = videoEnabled;
    });
    
    videoBtn.style.backgroundColor = videoEnabled ? '#3c4043' : '#ea4335';
});

// Screen sharing
screenShareBtn.addEventListener('click', async () => {
    if (!isScreenSharing) {
        try {
            screenShareStream = await navigator.mediaDevices.getDisplayMedia({
                video: true
            });
            
            const videoTrack = screenShareStream.getVideoTracks()[0];
            
            // Replace video track in all peer connections
            Object.keys(rtcPeerConnections).forEach(socketId => {
                const sender = rtcPeerConnections[socketId].getSenders().find(s => 
                    s.track.kind === 'video'
                );
                if (sender) {
                    sender.replaceTrack(videoTrack);
                }
            });
            
            // Replace local video
            localVideo.srcObject = screenShareStream;
            
            isScreenSharing = true;
            screenShareBtn.style.backgroundColor = '#8ab4f8';
            
            // Listen for screen share stop
            videoTrack.onended = () => {
                stopScreenSharing();
            };
        } catch (error) {
            console.error('Error sharing screen:', error);
        }
    } else {
        stopScreenSharing();
    }
});

// Stop screen sharing
function stopScreenSharing() {
    if (screenShareStream) {
        screenShareStream.getTracks().forEach(track => track.stop());
        
        // Restore video track from local stream
        const videoTrack = localStream.getVideoTracks()[0];
        
        // Replace video track in all peer connections
        Object.keys(rtcPeerConnections).forEach(socketId => {
            const sender = rtcPeerConnections[socketId].getSenders().find(s => 
                s.track.kind === 'video'
            );
            if (sender && videoTrack) {
                sender.replaceTrack(videoTrack);
            }
        });
        
        // Restore local video
        localVideo.srcObject = localStream;
        
        isScreenSharing = false;
        screenShareBtn.style.backgroundColor = '#3c4043';
    }
}

// Toggle chat panel
let chatVisible = true;
chatToggleBtn.addEventListener('click', () => {
    const chatPanel = document.querySelector('.chat-panel');
    chatVisible = !chatVisible;
    
    if (chatVisible) {
        chatPanel.style.display = 'flex';
    } else {
        chatPanel.style.display = 'none';
    }
    
    chatToggleBtn.style.backgroundColor = chatVisible ? '#3c4043' : '#ea4335';
});

// Send chat message
sendBtn.addEventListener('click', () => {
    sendChatMessage();
});

messageInput.addEventListener('keypress', e => {
    if (e.key === 'Enter') {
        sendChatMessage();
    }
});

function sendChatMessage() {
    const message = messageInput.value.trim();
    if (message) {
        socket.emit('chat-message', {
            room: roomId,
            username: username,
            message: message
        });
        
        addChatMessage(username, message);
        messageInput.value = '';
    }
}

// Add message to chat
function addChatMessage(sender, message) {
    const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    
    const messageEl = document.createElement('div');
    messageEl.className = 'message';
    
    const headerEl = document.createElement('div');
    headerEl.className = 'message-header';
    
    const nameEl = document.createElement('div');
    nameEl.className = 'sender-name';
    nameEl.textContent = sender === username ? 'You' : sender;
    
    const timeEl = document.createElement('div');
    timeEl.className = 'message-time';
    timeEl.textContent = time;
    
    const contentEl = document.createElement('div');
    contentEl.className = 'message-content';
    contentEl.textContent = message;
    
    headerEl.appendChild(nameEl);
    headerEl.appendChild(timeEl);
    messageEl.appendChild(headerEl);
    messageEl.appendChild(contentEl);
    
    chatMessages.appendChild(messageEl);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// End call
endCallBtn.addEventListener('click', () => {
    if (localStream) {
        localStream.getTracks().forEach(track => track.stop());
    }
    
    if (screenShareStream) {
        screenShareStream.getTracks().forEach(track => track.stop());
    }
    
    // Close all peer connections
    Object.keys(rtcPeerConnections).forEach(socketId => {
        rtcPeerConnections[socketId].close();
    });
    
    if (socket) {
        socket.disconnect();
    }
    
    window.location.reload();
});

// Handle cancel button in join form
document.querySelector('.cancel-btn').addEventListener('click', () => {
    userNameInput.value = '';
    roomIdInput.value = '';
});