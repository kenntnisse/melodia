/**
 * MusicXML Converter Utility
 * ---------------------------
 * Converts our internal note format to MusicXML for rendering with OSMD.
 * Supports chords (multiple notes at the same time step).
 * Includes rests for empty time steps between notes.
 */

export function notesToMusicXML(notes) {
  if (!notes || notes.length === 0) return ''
  
  // Sort notes by time
  const sortedNotes = [...notes].sort((a, b) => a.time - b.time)
  
  // Find the min and max time to determine the range
  const minTime = Math.min(...sortedNotes.map(n => n.time))
  const maxTime = Math.max(...sortedNotes.map(n => n.time))
  
  // Group notes by time step to handle chords
  const timeGroups = {}
  sortedNotes.forEach(note => {
    if (!timeGroups[note.time]) {
      timeGroups[note.time] = []
    }
    timeGroups[note.time].push(note)
  })
  
  // Build MusicXML string - single measure with all notes and rests
  let xml = `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="4.0">
  <work>
    <work-title>Generated Melody</work-title>
  </work>
  <identification>
    <encoding>
      <software>Melodia</software>
    </encoding>
  </identification>
  <part-list>
    <score-part id="P1">
      <part-name>Music</part-name>
    </score-part>
  </part-list>
  <part id="P1">
    <measure number="1">
      <attributes>
        <divisions>4</divisions>
        <key><fifths>0</fifths></key>
        <time><beats>4</beats><beat-type>4</beat-type></time>
        <clef><sign>G</sign><line>2</line></clef>
      </attributes>`
  
  // Add notes and rests for each time step from min to max
  for (let time = minTime; time <= maxTime; time++) {
    const notesAtTime = timeGroups[time]
    
    if (notesAtTime && notesAtTime.length > 0) {
      // Add all notes at this time step (supports chords!)
      notesAtTime.forEach(note => {
        const { step, alter } = getNoteStepAndAlter(note.pitch)
        const octave = Math.floor(note.pitch / 12) - 1
        // Use the note's duration, default to 4 (quarter note) if not specified
        const duration = note.duration || 4
        
        xml += `
      <note>
        <pitch>
          <step>${step}</step>
          <alter>${alter}</alter>
          <octave>${octave}</octave>
        </pitch>
        <duration>${duration}</duration>
        <voice>1</voice>
        <type>${getNoteType(duration)}</type>
      </note>`
      })
    } else {
      // Add a rest for this empty time step (quarter note rest = 4 divisions)
      xml += `
      <note>
        <rest/>
        <duration>4</duration>
        <voice>1</voice>
        <type>quarter</type>
      </note>`
    }
  }
  
  xml += `
    </measure>
  </part>
</score-partwise>`
  
  return xml
}

function getNoteStepAndAlter(pitch) {
  // MIDI pitch to note name and alteration
  // 0=C, 1=C#, 2=D, 3=D#, 4=E, 5=F, 6=F#, 7=G, 8=G#, 9=A, 10=A#, 11=B
  
  // Use direct lookup for correct note names (handles E-F and B-C half steps)
  const allNotes = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
  
  const noteInOctave = pitch % 12
  const step = allNotes[noteInOctave].replace('#', '')
  const alter = [0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 1, 0][noteInOctave]
  
  return { step, alter }
}

function getNoteType(duration) {
  // Map divisions to note type
  switch (duration) {
    case 16: return 'whole'
    case 8: return 'half'
    case 4: return 'quarter'
    case 2: return 'eighth'
    case 1: return 'sixteenth'
    default: return 'quarter'
  }
}
