/**
 * Melody Editor Component
 * -----------------------
 * Interactive editor with piano roll and sheet music views.
 * Supports wide pitch range and sustained notes.
 * Supports chords (multiple notes at the same time).
 * Click and drag to create notes of varying lengths.
 * Includes rests for empty time steps between notes.
 * Notes visually span their duration in the piano roll.
 */

import { useState, useEffect, useCallback, useRef } from 'react'
import SheetMusicView from './SheetMusicView'
import './MelodyEditor.css'

function MelodyEditor({ onNotesChange }) {
  const [notes, setNotes] = useState([])
  const [isPlaying, setIsPlaying] = useState(false)
  const [playingNotes, setPlayingNotes] = useState([]) // Changed to array for chords
  const [viewMode, setViewMode] = useState('piano-roll') // 'piano-roll' or 'sheet-music'
  
  // Drag state for creating sustained notes
  const [isDragging, setIsDragging] = useState(false)
  const dragStartRef = useRef(null)
  const dragEndRef = useRef(null)
  
  // Configuration
  const startPitch = 36 // C2 (wider range)
  const endPitch = 84 // C6 (4 octaves)
  const cols = 32 // More time steps
  
  // Refs for audio and timeouts
  const audioContextRef = useRef(null)
  const playTimeoutsRef = useRef([])
  
  // Notify parent component when notes change
  useEffect(() => {
    onNotesChange(notes)
  }, [notes, onNotesChange])
  
  // Cleanup timeouts when component unmounts or playing changes
  useEffect(() => {
    return () => {
      playTimeoutsRef.current.forEach(clearTimeout)
      if (audioContextRef.current) {
        audioContextRef.current.close()
        audioContextRef.current = null
      }
    }
  }, [])
  
  // Ensure AudioContext is created and resumed
  const getAudioContext = () => {
    if (!audioContextRef.current) {
      audioContextRef.current = new (window.AudioContext || window.webkitAudioContext)()
    }
    
    // Resume if suspended (required by some browsers after user interaction)
    if (audioContextRef.current.state === 'suspended') {
      audioContextRef.current.resume()
    }
    
    return audioContextRef.current
  }
  
  // Convert MIDI pitch to frequency
  const midiToFrequency = (midiNote) => {
    return 440 * Math.pow(2, (midiNote - 69) / 12)
  }
  
  // Get note name from MIDI pitch
  const getNoteName = (pitch) => {
    const noteNames = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    return noteNames[pitch % 12] + (Math.floor(pitch / 12) - 1)
  }
  
  // Play a single note with audio using its duration
  const playNote = (pitch, durationDivisions = 4) => {
    const ctx = getAudioContext()
    
    // Calculate duration in seconds (300ms per division)
    const durationSeconds = (durationDivisions / 4) * 0.5
    
    const frequency = midiToFrequency(pitch)
    
    const oscillator = ctx.createOscillator()
    const gainNode = ctx.createGain()
    
    oscillator.type = 'sine'
    oscillator.frequency.setValueAtTime(frequency, ctx.currentTime)
    
    // Envelope for smooth sound
    gainNode.gain.setValueAtTime(0, ctx.currentTime)
    gainNode.gain.linearRampToValueAtTime(0.3, ctx.currentTime + 0.01)
    gainNode.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + durationSeconds)
    
    oscillator.connect(gainNode)
    gainNode.connect(ctx.destination)
    
    oscillator.start(ctx.currentTime)
    oscillator.stop(ctx.currentTime + durationSeconds)
  }
  
  // Play multiple notes simultaneously (chord)
  const playChord = (notesToPlay, durationDivisions = 4) => {
    notesToPlay.forEach(note => {
      playNote(note.pitch, durationDivisions)
    })
  }
  
  // Handle cell mousedown - start drag
  const handleCellMouseDown = useCallback((pitch, time) => {
    setIsDragging(true)
    dragStartRef.current = { pitch, time }
    dragEndRef.current = { pitch, time }
  }, [])
  
  // Handle cell mouseenter during drag - extend selection
  const handleCellMouseEnter = useCallback((pitch, time) => {
    if (!isDragging || !dragStartRef.current) return
    
    // Use the STARTING row's pitch for the preview (not the current cell's pitch)
    const startPitch = dragStartRef.current.pitch
    
    // Update drag end to current position
    dragEndRef.current = { pitch, time }
    
    // Preview: show what note will be created
    const startTime = Math.min(dragStartRef.current.time, time)
    const endTime = Math.max(dragStartRef.current.time, time)
    const duration = (endTime - startTime + 1) * 4 // 4 divisions per cell
    
    setNotes(prevNotes => {
      // Add preview note with the STARTING row's pitch
      // No overlap filtering - allow chords!
      return [...prevNotes, { 
        pitch: startPitch, 
        time: startTime, 
        duration,
        isPreview: true 
      }]
    })
  }, [isDragging])
  
  // Handle mouseup - finalize the note
  const handleMouseUp = useCallback(() => {
    if (!isDragging || !dragStartRef.current || !dragEndRef.current) {
      setIsDragging(false)
      dragStartRef.current = null
      dragEndRef.current = null
      return
    }
    
    // Capture ref values in local variables to prevent null access during state update
    const startNote = dragStartRef.current
    const endNote = dragEndRef.current
    
    const startTime = Math.min(startNote.time, endNote.time)
    const endTime = Math.max(startNote.time, endNote.time)
    const duration = (endTime - startTime + 1) * 4 // 4 divisions per cell
    
    console.log('Creating note:', { pitch: startNote.pitch, time: startTime, duration })
    
    // Create the new note without filtering overlaps - allow chords!
    setNotes(prevNotes => {
      return [...prevNotes, { 
        pitch: startNote.pitch, 
        time: startTime, 
        duration 
      }]
    })
    
    setIsDragging(false)
    dragStartRef.current = null
    dragEndRef.current = null
  }, [isDragging])
  
  // Clear all notes
  const handleClear = () => {
    setNotes([])
  }
  
  // Play the melody with audio and visual feedback (including rests)
  const handlePlay = () => {
    if (isPlaying || notes.length === 0) return
    
    setIsPlaying(true)
    playTimeoutsRef.current = []
    
    const sortedNotes = [...notes].sort((a, b) => a.time - b.time)
    const minTime = Math.min(...sortedNotes.map(n => n.time))
    const maxTime = Math.max(...sortedNotes.map(n => n.time))
    
    // Group notes by their start time for chord support
    const notesByTime = {}
    sortedNotes.forEach(note => {
      if (!notesByTime[note.time]) {
        notesByTime[note.time] = []
      }
      notesByTime[note.time].push(note)
    })
    
    // Track which notes have already been played (to avoid replaying sustained notes)
    const playedNotes = new Set()
    
    // Use recursive approach to ensure sequential execution
    let currentTime = 0
    let currentLoopTime = minTime
    
    const playNext = () => {
      if (currentLoopTime > maxTime) {
        setPlayingNotes([])
        setIsPlaying(false)
        return
      }
      
      // Get all notes that are ACTIVE at this time step
      const activeNotesAtTime = sortedNotes.filter(note => 
        currentLoopTime >= note.time && currentLoopTime < note.time + (note.duration / 4)
      )
      
      if (activeNotesAtTime.length > 0) {
        // Find notes that haven't been played yet (notes starting at this time step)
        const newNotesToPlay = activeNotesAtTime.filter(note => !playedNotes.has(note))
        
        // Calculate duration based on longest active note
        const maxDuration = Math.max(...activeNotesAtTime.map(n => n.duration))
        const noteTimeSteps = maxDuration / 4
        const durationMs = noteTimeSteps * 300
        
        // Play only the new notes (not sustained ones)
        if (newNotesToPlay.length > 0) {
          playChord(newNotesToPlay, maxDuration)
        }
        
        // Mark all active notes as played
        activeNotesAtTime.forEach(note => playedNotes.add(note))
        
        // Update visual feedback for ALL active notes (including sustained ones)
        setPlayingNotes(activeNotesAtTime.map(note => ({
          pitch: note.pitch,
          time: note.time,
          duration: note.duration,
          isRest: false
        })))
        
        // Clear highlight after longest note duration
        const clearTimeoutId = setTimeout(() => {
          setPlayingNotes([])
        }, durationMs)
        
        playTimeoutsRef.current.push(clearTimeoutId)
        
        // Advance time by 1 (always advance by 1 to catch all overlapping notes)
        currentTime += 1
        currentLoopTime += 1
        
        // Schedule next after current note/rest finishes
        const nextTimeoutId = setTimeout(playNext, durationMs)
        playTimeoutsRef.current.push(nextTimeoutId)
      } else {
        // No notes are active - play a rest
        const restMs = 300
        
        setPlayingNotes([])
        setPlayingNotes([{ pitch: null, time: currentLoopTime, isRest: true }])
        
        const clearTimeoutId = setTimeout(() => {
          setPlayingNotes([])
        }, restMs)
        
        playTimeoutsRef.current.push(clearTimeoutId)
        
        // Advance time by 1 quarter note (1 time step)
        currentTime += 1
        currentLoopTime += 1
        
        const nextTimeoutId = setTimeout(playNext, restMs)
        playTimeoutsRef.current.push(nextTimeoutId)
      }
    }
    
    // Start playing
    const initialTimeoutId = setTimeout(playNext, 0)
    playTimeoutsRef.current.push(initialTimeoutId)
  }
  
  // Generate note sequence for export
  const getNoteSequence = () => {
    return notes.filter(n => !n.isPreview).map(n => `${n.pitch},${n.time}`).join(',')
  }
  
  // Check if a cell is part of the current drag selection
  const isCellInDragSelection = (pitch, time) => {
    if (!isDragging || !dragStartRef.current || !dragEndRef.current) return false
    if (pitch !== dragStartRef.current.pitch) return false
    
    const startTime = Math.min(dragStartRef.current.time, dragEndRef.current.time)
    const endTime = Math.max(dragStartRef.current.time, dragEndRef.current.time)
    
    return time >= startTime && time <= endTime
  }
  
  // Check if a cell is part of any note's duration span (handles overlaps correctly)
  const getNoteAtCell = (pitch, time) => {
    // Find all notes that could cover this cell
    const candidateNotes = notes.filter(n => 
      !n.isPreview && n.pitch === pitch && time >= n.time && time < n.time + (n.duration / 4)
    )
    
    if (candidateNotes.length === 0) return null
    
    // Sort by start time and return the earliest note (the one that "owns" this time step)
    const sortedByStartTime = candidateNotes.sort((a, b) => a.time - b.time)
    
    return sortedByStartTime[0]
  }
  
  // Check if a cell is currently playing (highlight entire note duration for all notes in chord)
  const isCellPlaying = (pitch, time) => {
    if (playingNotes.length === 0) return false
    
    // Check each note in the chord
    return playingNotes.some(playingNote => {
      if (playingNote.isRest) return false
      
      const { pitch: playingPitch, time: playingTime, duration } = playingNote
      
      // Check if this cell's pitch matches the playing note
      if (pitch !== playingPitch) return false
      
      // Check if this cell is within the playing note's duration span
      return time >= playingTime && time < playingTime + (duration / 4)
    })
  }
  
  // Check if a cell is currently resting
  const isCellResting = (time) => {
    return playingNotes.some(playingNote => playingNote.isRest && playingNote.time === time)
  }
  
  // Reset drag state when mouse leaves the grid
  const handleMouseLeave = useCallback(() => {
    if (isDragging) {
      setIsDragging(false)
      dragStartRef.current = null
      dragEndRef.current = null
    }
  }, [isDragging])
  
  return (
    <div className="melody-editor">
      {/* Header with controls */}
      <div className="editor-header">
        <h3>Melody Editor</h3>
        <div className="controls">
          <button onClick={handleClear} disabled={isPlaying}>Clear</button>
          <button onClick={handlePlay} disabled={isPlaying || notes.length === 0}>
            {isPlaying ? 'Playing...' : 'Play'}
          </button>
          
          <div className="instructions">
            <small>Click and drag to create notes. Notes span their duration visually.</small>
          </div>
          
          <button 
            className={`view-toggle ${viewMode === 'piano-roll' ? 'active' : ''}`}
            onClick={() => setViewMode('piano-roll')}
          >
            Piano Roll
          </button>
          <button 
            className={`view-toggle ${viewMode === 'sheet-music' ? 'active' : ''}`}
            onClick={() => setViewMode('sheet-music')}
          >
            Sheet Music
          </button>
        </div>
      </div>
      
      {/* Piano Roll View */}
      {viewMode === 'piano-roll' && (
        <div className="piano-roll-view" onMouseLeave={handleMouseLeave}>
          <div className="piano-roll-grid">
            {/* Time headers */}
            <div className="time-headers">
              <div></div>
              {Array.from({ length: cols }, (_, i) => (
                <div key={i} className="time-header">{i}</div>
              ))}
            </div>
            
            {/* Note rows */}
            {Array.from({ length: endPitch - startPitch + 1 }, (_, rowIndex) => {
              const pitch = endPitch - rowIndex
              const noteName = getNoteName(pitch)
              
              return (
                <div key={rowIndex} className="note-row">
                  <div className="note-label">{noteName}</div>
                  {Array.from({ length: cols }, (_, colIndex) => {
                    const time = colIndex
                    const noteAtCell = getNoteAtCell(pitch, time)
                    const isPlayingThisCell = isCellPlaying(pitch, time)
                    const isRestingThisCell = isCellResting(time)
                    const isInDragSelection = isCellInDragSelection(pitch, time)
                    
                    // Determine cell class based on state
                    let cellClass = 'cell'
                    if (isPlayingThisCell) {
                      cellClass += ' playing'
                    } else if (isRestingThisCell) {
                      cellClass += ' resting'
                    } else if (noteAtCell) {
                      cellClass += ' active'
                    }
                    
                    if (isInDragSelection) {
                      cellClass += ' dragging'
                    }
                    
                    return (
                      <div
                        key={colIndex}
                        className={cellClass}
                        onMouseDown={() => handleCellMouseDown(pitch, time)}
                        onMouseEnter={() => handleCellMouseEnter(pitch, time)}
                        onMouseUp={handleMouseUp}
                      />
                    )
                  })}
                </div>
              )
            })}
          </div>
        </div>
      )}
      
      {/* Sheet Music View */}
      {viewMode === 'sheet-music' && (
        <SheetMusicView notes={notes.filter(n => !n.isPreview)} playingNotes={playingNotes} />
      )}
      
      {/* Export notes as text */}
      <div className="export-section">
        <p><strong>Note Sequence:</strong></p>
        <input 
          type="text" 
          value={getNoteSequence()}
          readOnly
          onClick={(e) => e.target.select()}
        />
      </div>
    </div>
  )
}

export default MelodyEditor
