/**
 * Sheet Music View Component
 * --------------------------
 * Renders sheet music using OpenSheetMusicDisplay (OSMD).
 * Supports real-time playback highlighting.
 */

import { useEffect, useRef, useState } from 'react'
import { OpenSheetMusicDisplay } from 'opensheetmusicdisplay'
import { notesToMusicXML } from '../utils/musicxml'
import './SheetMusicView.css'

function SheetMusicView({ notes, playingNotes }) {
  const osmdRef = useRef(null)
  const containerRef = useRef(null)
  const [isPlaying, setIsPlaying] = useState(false)
  const [isResting, setIsResting] = useState(false)
  
  useEffect(() => {
    if (!containerRef.current || !notes || notes.length === 0) return
    
    // Validate and filter notes, preserving duration
    const validNotes = (notes || [])
      .filter(note => 
        note && 
        typeof note.pitch === 'number' && 
        typeof note.time === 'number' &&
        !isNaN(note.pitch) && 
        !isNaN(note.time)
      )
      .map(note => ({
        pitch: Math.round(note.pitch),
        time: Math.round(note.time),
        duration: note.duration !== undefined ? Math.round(note.duration) : 4
      }))
    
    if (validNotes.length === 0) {
      console.warn('No valid notes to render')
      return
    }
    
    // Generate MusicXML from notes
    const musicXML = notesToMusicXML(validNotes)
    
    // Debug: log the XML structure
    console.log('Generated MusicXML:', musicXML)
    
    // Destroy existing OSMD instance if it exists
    if (osmdRef.current) {
      try {
        osmdRef.current.destroy()
      } catch (e) {
        // Ignore errors during cleanup
      }
      osmdRef.current = null
    }
    
    // Clear the container
    containerRef.current.innerHTML = ''
    
    // Create a new OSMD instance
    osmdRef.current = new OpenSheetMusicDisplay(containerRef.current, {
      autoResize: true,
      backend: 'svg',
    })
    
    // Load and render the MusicXML
    osmdRef.current.load(musicXML)
      .then(() => {
        if (osmdRef.current) {
          osmdRef.current.render()
        }
      })
      .catch(error => {
        console.error('OSMD Error:', error)
        console.error('Error stack:', error.stack)
      })
    
    // Cleanup on unmount - only run once
    return () => {
      if (osmdRef.current) {
        try {
          osmdRef.current.destroy()
        } catch (e) {
          // Ignore errors during cleanup
        }
        osmdRef.current = null
      }
    }
  }, [notes])
  
  // Update playback status based on playingNotes
  useEffect(() => {
    if (!playingNotes || playingNotes.length === 0) {
      setIsPlaying(false)
      setIsResting(false)
      return
    }
    
    const activeNotes = playingNotes.filter(n => !n.isRest)
    if (activeNotes.length > 0) {
      setIsPlaying(true)
      setIsResting(false)
    } else if (playingNotes[0]?.isRest) {
      setIsPlaying(false)
      setIsResting(true)
    } else {
      setIsPlaying(false)
      setIsResting(false)
    }
  }, [playingNotes])
  
  if (!notes || notes.length === 0) {
    return <div className="sheet-music-empty">Draw some notes to see sheet music</div>
  }
  
  return (
    <div className="sheet-music-container" ref={containerRef}>
      <p className={`help-text ${isPlaying ? 'playing' : ''} ${isResting ? 'resting' : ''}`}>
        {isPlaying ? '▶ Playing...' : isResting ? '○ Rest...' : 'Rendering sheet music...'}
      </p>
    </div>
  )
}

export default SheetMusicView
