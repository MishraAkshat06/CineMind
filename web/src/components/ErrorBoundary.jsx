import { Component } from 'react'
import Glass from './Glass'
import NeuButton from './NeuButton'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false }
  }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="page-main">
          <Glass tier="solid" style={{ padding: 'var(--space-6)', display: 'grid', gap: 'var(--space-4)' }} role="alert">
            <h1>Something went wrong</h1>
            <p style={{ color: 'var(--text-secondary)' }}>
              An unexpected display error occurred. Reload the page to continue.
            </p>
            <div>
              <NeuButton variant="accent" onClick={() => window.location.reload()}>
                Reload page
              </NeuButton>
            </div>
          </Glass>
        </div>
      )
    }
    return this.props.children
  }
}
