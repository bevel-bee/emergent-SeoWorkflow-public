import { useState } from "react";
import "./App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import SEOFormPage from "./components/SEOFormPage";
import SubmissionStatus from "./components/SubmissionStatus";

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<SEOFormPage />} />
          <Route path="/status/:submissionId" element={<SubmissionStatus />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;