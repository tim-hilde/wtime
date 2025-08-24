import React, { useState } from 'react';
import './App.css';

function App() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [projects, setProjects] = useState('');
  const [message, setMessage] = useState('');
  const [downloadLink, setDownloadLink] = useState('');

  const handleFileChange = (event) => {
    setSelectedFile(event.target.files[0]);
  };

  const handleProjectsChange = (event) => {
    setProjects(event.target.value);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setMessage('Processing...');
    setDownloadLink('');

    if (!selectedFile) {
      setMessage('Please select a CSV file.');
      return;
    }

    const formData = new FormData();
    formData.append('file', selectedFile);
    
    // Split projects by comma and trim whitespace
    const projectArray = projects.split(',').map(p => p.trim()).filter(p => p.length > 0);
    projectArray.forEach(p => formData.append('projects', p));

    try {
      const response = await fetch('http://localhost:8000/process/', {
        method: 'POST',
        body: formData,
      });

      if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        setDownloadLink(url);
        setMessage('Processing complete! Click the link to download.');
      } else {
        const errorText = await response.text();
        setMessage(`Error: ${response.status} - ${errorText}`);
      }
    } catch (error) {
      setMessage(`Network error: ${error.message}`);
    }
  };

  return (
    <div className="App">
      <header className="App-header">
        <h1>wtime Zeiterfassungs-Assistent</h1>
        <p>Lade deine CSV-Datei hoch und kategorisiere Aktivitäten mit LLM.</p>
      </header>
      <main>
        <form onSubmit={handleSubmit} className="upload-form">
          <div className="form-group">
            <label htmlFor="csvFile">CSV-Datei auswählen:</label>
            <input
              type="file"
              id="csvFile"
              accept=".csv"
              onChange={handleFileChange}
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="projects">Projekte (kommagetrennt):</label>
            <textarea
              id="projects"
              rows="5"
              placeholder="Projekt A, Internes Meeting, Kunden-Support"
              value={projects}
              onChange={handleProjectsChange}
              required
            ></textarea>
          </div>
          <button type="submit">Verarbeiten</button>
        </form>

        {message && <p className="message">{message}</p>}
        {downloadLink && (
          <a href={downloadLink} download="processed_timesheet.csv" className="download-link">
            Download verarbeitete CSV
          </a>
        )}
      </main>
    </div>
  );
}

export default App;