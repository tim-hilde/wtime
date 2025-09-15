import React, { useState, useEffect, useRef } from 'react';
import './App.css';

function App() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [projects, setProjects] = useState('');
  const [message, setMessage] = useState('');
  const [downloadLink, setDownloadLink] = useState('');
  const [taskId, setTaskId] = useState(null);
  const [skipLlm, setSkipLlm] = useState(false);

  const pollingInterval = useRef(null);

  const handleFileChange = (event) => {
    setSelectedFile(event.target.files[0]);
  };

  const handleProjectsChange = (event) => {
    setProjects(event.target.value);
  };

  const handleSkipLlmChange = (event) => {
    setSkipLlm(event.target.checked);
  };

  const checkStatus = async (id) => {
    try {
      const response = await fetch(`http://localhost:8000/status/${id}`);
      if (response.ok) {
        const data = await response.json();
        if (data.status === 'completed') {
          setDownloadLink(`http://localhost:8000/download/${id}`);
          setMessage('Processing complete! Click the link to download.');
          clearInterval(pollingInterval.current);
          setTaskId(null);
        } else if (data.status === 'error') {
          setMessage(`Error during processing: ${data.error}`);
          clearInterval(pollingInterval.current);
          setTaskId(null);
        }
      } else {
        setMessage('Error checking status.');
        clearInterval(pollingInterval.current);
        setTaskId(null);
      }
    } catch (error) {
      setMessage(`Network error while checking status: ${error.message}`);
      clearInterval(pollingInterval.current);
      setTaskId(null);
    }
  };

  useEffect(() => {
    if (taskId) {
      pollingInterval.current = setInterval(() => {
        checkStatus(taskId);
      }, 5000); // Poll every 5 seconds
    }
    return () => clearInterval(pollingInterval.current);
  }, [taskId]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setMessage('Processing...');
    setDownloadLink('');
    setTaskId(null);

    if (!selectedFile) {
      setMessage('Please select a CSV file.');
      return;
    }

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('skip_llm', skipLlm);
    
    const projectArray = projects.split(',').map(p => p.trim()).filter(p => p.length > 0);
    projectArray.forEach(p => formData.append('projects', p));

    try {
      const response = await fetch('http://localhost:8000/process/', {
        method: 'POST',
        body: formData,
      });

      if (response.ok) {
        const data = await response.json();
        setTaskId(data.task_id);
        setMessage('File upload successful. Processing started... This may take a while.');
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
              required={!skipLlm}
            ></textarea>
          </div>
          <div className="form-group">
            <label>
              <input
                type="checkbox"
                checked={skipLlm}
                onChange={handleSkipLlmChange}
              />
              Nur CSV transformieren (LLM überspringen)
            </label>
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
