/**
 * Main Application Component
 * --------------------------
 * This component renders the main UI for the Melodia app.
 * It fetches data from the backend API to verify connectivity
 * and provides an upload form for MIDI files.
 */

import { useState, useEffect } from 'react'
import './App.css'

function App() {
  // State to hold the message from the backend
  const [message, setMessage] = useState('Connecting...')
  // State to hold upload status
  const [uploadStatus, setUploadStatus] = useState(null)
  // State to hold selected file
  const [selectedFile, setSelectedFile] = useState(null)

  useEffect(() => {
    // Try to connect with retry logic
    const connectWithRetry = async (retries = 5) => {
      for (let i = 0; i < retries; i++) {
        try {
          console.log(`Connection attempt ${i + 1}/${retries}...`)
          const response = await fetch('/api/')
          if (response.ok) {
            const data = await response.json()
            setMessage(data.message)
            return
          }
        } catch (err) {
          console.log(`Attempt ${i + 1} failed:`, err.message)
          // Wait longer between retries
          await new Promise(resolve => setTimeout(resolve, 2000))
        }
      }
      setMessage('Backend not ready. Please ensure it is running.')
    }
    
    connectWithRetry()
  }, [])

  const handleFileChange = (event) => {
    setSelectedFile(event.target.files[0])
    setUploadStatus(null)
  }

  const handleUpload = async () => {
    if (!selectedFile) return
    
    setUploadStatus('Uploading...')
    
    const formData = new FormData()
    formData.append('file', selectedFile)
    
    try {
      console.log('Uploading file:', selectedFile.name)
      
      const response = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      })
      
      console.log('Response status:', response.status)
      
      if (response.ok) {
        const data = await response.json()
        setUploadStatus(`Success! ${data.message}`)
        setSelectedFile(null)
      } else {
        const error = await response.json()
        console.error('Upload error:', error)
        setUploadStatus(`Error: ${error.detail || 'Unknown error'}`)
      }
    } catch (err) {
      console.error('Network error:', err)
      setUploadStatus(`Network Error: ${err.message}`)
    }
  }

  return (
    <div className="App">
      <h1>Melodia 🎵</h1>
      <p>Status: {message}</p>
      
      <div className="upload-section">
        <h3>Upload MIDI File</h3>
        <input type="file" accept=".mid" onChange={handleFileChange} />
        <button onClick={handleUpload} disabled={!selectedFile}>
          Upload
        </button>
        {uploadStatus && <p className="status">{uploadStatus}</p>}
      </div>
    </div>
  )
}

export default App
