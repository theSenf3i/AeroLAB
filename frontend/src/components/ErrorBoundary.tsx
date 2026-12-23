import React from "react";

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  ErrorBoundaryState
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(err: Error): ErrorBoundaryState {
    return { hasError: true, message: err.message };
  }

  render(): React.ReactNode {
    if (this.state.hasError) {
      return (
        <div className="aero-pane" style={{ padding: 24, margin: 12 }}>
          <h2 style={{ marginTop: 0 }}>Erro inesperado na interface</h2>
          <p>{this.state.message}</p>
          <button
            type="button"
            className="gel-btn gel-btn--aqua"
            onClick={() => this.setState({ hasError: false, message: "" })}
          >
            Tentar Novamente
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
