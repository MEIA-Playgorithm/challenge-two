import { Component, type ErrorInfo, type ReactNode } from "react";

// Catches a render error in one page, so the shell stays and the rest of the app keeps working.
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(error, info.componentStack);
  }

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    return (
      <div className="page">
        <div className="state error" role="alert">
          <h3>Could not show this page</h3>
          <p>The app made a mistake here. Your plan is safe. Try again, or open another page.</p>
          <details className="faint">
            <summary>Technical detail</summary>
            {error.message}
          </details>
          <button className="btn small" onClick={() => this.setState({ error: null })}>
            Try again
          </button>
        </div>
      </div>
    );
  }
}
