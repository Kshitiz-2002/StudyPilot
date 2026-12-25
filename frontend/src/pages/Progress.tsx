import { useEffect, useState } from "react";
import { api, messageOf, type Topic } from "../api";

export function Progress() {
  const [topics, setTopics] = useState<Topic[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.progress().then(setTopics, (problem) => setError(messageOf(problem)));
  }, []);

  return (
    <>
      <h1>Progress</h1>
      <p className="muted">Based on your graded quiz answers. Weakest topics first.</p>
      {error && <p role="alert">{error}</p>}
      {topics?.length === 0 && <p>Nothing graded yet. Ask the tutor to quiz you.</p>}
      <ul className="list">
        {topics?.map((topic) => (
          <li key={topic.topic}>
            <div>
              <strong>{topic.topic}</strong>
              <small>
                {topic.attempts} {topic.attempts === 1 ? "answer" : "answers"}
              </small>
            </div>
            <label className="mastery">
              {Math.round(topic.mastery * 100)}%
              <progress aria-label={`Mastery of ${topic.topic}`} value={topic.mastery} max={1} />
            </label>
          </li>
        ))}
      </ul>
    </>
  );
}
