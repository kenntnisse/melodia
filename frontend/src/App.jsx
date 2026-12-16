/**
 * Main Application Component
 * --------------------------
 * This component renders the main UI for the Melodia app.
 * It provides upload, melody search (via melody editor), and text search functionality.
 */

import { useState, useEffect } from 'react'
import MelodyEditor from './components/MelodyEditor'
import './App.css'

function App() {
  const [message, setMessage] = useState('Connecting...')
  const [uploadStatus, setUploadStatus] = useState(null)
  const [selectedFile, setSelectedFile] = useState(null)
  
  // Database stats
  const [stats, setStats] = useState({ song_count: 0, melody_count: 0 })
  
  // Melody search state
  const [searchResults, setSearchResults] = useState([])
  const [searchLoading, setSearchLoading] = useState(false)
  const [currentNotes, setCurrentNotes] = useState([])
  const [llmAnalysis, setLlmAnalysis] = useState(null)
  const [llmModel, setLlmModel] = useState(null)
  const [searchMessage, setSearchMessage] = useState('')
  
  // Text search state
  const [textSearchQuery, setTextSearchQuery] = useState('')
  const [textSearchResults, setTextSearchResults] = useState([])
  const [textSearchLoading, setTextSearchLoading] = useState(false)

  useEffect(() => {
    const connectWithRetry = async (retries = 5) => {
      for (let i = 0; i < retries; i++) {
        try {
          const response = await fetch('/api/')
          if (response.ok) {
            const data = await response.json()
            setMessage(data.message)
            
            // Fetch database stats
            const statsResponse = await fetch('/api/stats')
            if (statsResponse.ok) {
              const statsData = await statsResponse.json()
              setStats(statsData)
            }
            return
          }
        } catch (err) {
          console.log(`Connection attempt ${i + 1} failed, retrying...`)
          await new Promise(resolve => setTimeout(resolve, 2000))
        }
      }
      setMessage('Backend not ready. Please wait...')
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
      const response = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      })
      
      if (response.ok) {
        const data = await response.json()
        setUploadStatus(`Success! ${data.message}`)
        setSelectedFile(null)
        
        // Refresh stats after upload
        const statsResponse = await fetch('/api/stats')
        if (statsResponse.ok) {
          const statsData = await statsResponse.json()
          setStats(statsData)
        }
      } else {
        const error = await response.json()
        setUploadStatus(`Error: ${error.detail || 'Unknown error'}`)
      }
    } catch (err) {
      setUploadStatus(`Network Error: ${err.message}`)
    }
  }

  const handleNotesChange = (notes) => {
    setCurrentNotes(notes)
  }

  const handleMelodySearch = async () => {
    if (currentNotes.length === 0) return
    
    setSearchLoading(true)
    setSearchResults([])
    setLlmAnalysis(null)
    setLlmModel(null)
    setSearchMessage('')
    
    // Convert notes to string format: pitch,time,pitch,time...
    const notesString = currentNotes.map(n => `${n.pitch},${n.time}`).join(',')
    
    try {
      // Use the analyze endpoint which returns both search results AND LLM analysis
      const response = await fetch(`/api/search/analyze?notes=${encodeURIComponent(notesString)}`)
      
      if (response.ok) {
        const data = await response.json()
        
        // Set search results
        setSearchResults(data.similar_songs || [])
        
        // Set LLM analysis if available
        if (data.llm_analysis) {
          setLlmAnalysis(data.llm_analysis)
          setLlmModel(data.model)
        } else {
          // LLM not configured - show message
          setSearchMessage(data.message || 'LLM analysis unavailable. Configure LITELLM_BASE_URL and LITELLM_API_KEY to enable.')
        }
      } else {
        const error = await response.json()
        setSearchResults([])
        setLlmAnalysis(null)
        alert(`Search Error: ${error.detail}`)
      }
    } catch (err) {
      setSearchResults([])
      setLlmAnalysis(null)
      alert(`Network Error: ${err.message}`)
    } finally {
      setSearchLoading(false)
    }
  }

  const handleTextSearch = async () => {
    if (!textSearchQuery.trim()) return
    
    setTextSearchLoading(true)
    setTextSearchResults([])
    
    try {
      const response = await fetch(`/api/search/text?q=${encodeURIComponent(textSearchQuery)}`)
      
      if (response.ok) {
        const data = await response.json()
        setTextSearchResults(data.results || [])
      } else {
        const error = await response.json()
        setTextSearchResults([])
        alert(`Search Error: ${error.detail}`)
      }
    } catch (err) {
      setTextSearchResults([])
      alert(`Network Error: ${err.message}`)
    } finally {
      setTextSearchLoading(false)
    }
  }

  // Format LLM analysis text into sections
  const formatAnalysis = (text) => {
    if (!text) return null
    
    // Split by common section headers
    const sections = text.split(/(?=##|\*\*.*\*\*)/).filter(s => s.trim())
    
    return sections.map((section, index) => {
      // Check if this is a header line
      const headerMatch = section.match(/^\*\*(.+?)\*\*/m)
      const header = headerMatch ? headerMatch[1] : null
      
      // Get content after header
      const content = header ? section.replace(headerMatch[0], '').trim() : section.trim()
      
      return (
        <div key={index} className="analysis-section">
          {header && <h4>{header}</h4>}
          <div className="analysis-content">{content}</div>
        </div>
      )
    })
  }

  return (
    <div className="App">
      <h1>Melodia 🎵</h1>
      <p>Status: {message}</p>
      
      {/* Database Stats */}
      <div className="stats-section">
        <h3>Database Statistics</h3>
        <p>Songs: {stats.song_count} | Melodies: {stats.melody_count}</p>
      </div>

      {/* Upload Section */}
      <div className="upload-section">
        <h3>Upload MIDI File</h3>
        <input type="file" accept=".mid" onChange={handleFileChange} />
        <button onClick={handleUpload} disabled={!selectedFile}>
          Upload
        </button>
        {uploadStatus && <p className="status">{uploadStatus}</p>}
      </div>

      {/* Text Search Section */}
      <div className="search-section">
        <h3>Search by Name or Artist</h3>
        <input 
          type="text" 
          placeholder="Enter song title or artist name..."
          value={textSearchQuery}
          onChange={(e) => setTextSearchQuery(e.target.value)}
          onKeyPress={(e) => e.key === 'Enter' && handleTextSearch()}
        />
        <button onClick={handleTextSearch} disabled={textSearchLoading}>
          {textSearchLoading ? 'Searching...' : 'Search'}
        </button>
        
        {/* Results */}
        {textSearchResults.length > 0 && (
          <div className="results">
            <h4>Results:</h4>
            <ul>
              {textSearchResults.map((result, index) => (
                <li key={index}>
                  <strong>{result.title}</strong> - {result.artist}
                  {result.album && <span> ({result.album})</span>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Melody Editor & Search */}
      <div className="melody-section">
        <MelodyEditor onNotesChange={handleNotesChange} />
        
        <button onClick={handleMelodySearch} disabled={searchLoading || currentNotes.length === 0}>
          {searchLoading ? 'Searching...' : 'Search Melody'}
        </button>
        
        {/* LLM Analysis - shown when available */}
        {llmAnalysis && (
          <div className="analysis-section">
            <h3>🎼 Melodic Analysis</h3>
            {llmModel && <p className="model-used">Powered by: {llmModel}</p>}
            {formatAnalysis(llmAnalysis)}
          </div>
        )}
        
        {/* Search message (e.g., LLM not configured) */}
        {searchMessage && (
          <div className="search-message info">
            <p>{searchMessage}</p>
          </div>
        )}
        
        {/* Results */}
        {searchResults.length > 0 && (
          <div className="results">
            <h4>Similar Songs:</h4>
            <ul>
              {searchResults.map((result, index) => (
                <li key={index}>
                  <strong>{result.title}</strong> - {result.artist} 
                  <span className="similarity"> ({(result.similarity * 100).toFixed(0)}% match)</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}

export default App
