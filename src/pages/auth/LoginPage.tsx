import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Mail, Lock, ArrowRight, Sparkles } from 'lucide-react'
import { AuthLayout } from '../../layouts/AuthLayout'
import { Card, CardContent } from '../../components/ui/Card'
import { Input } from '../../components/ui/Input'
import { Checkbox } from '../../components/ui/Checkbox'
import { Button } from '../../components/ui/Button'
import { Alert } from '../../components/ui/Alert'
import { Modal } from '../../components/ui/Modal'

interface LoginFormErrors {
  email?: string
  password?: string
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/**
 * FlowPilot AI enterprise SaaS login page with frontend-only validation,
 * show/hide password toggle, Remember Me, Forgot Password modal,
 * Sign In button, and Create Account navigation link.
 */
export function LoginPage() {
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [rememberMe, setRememberMe] = useState(true)
  const [errors, setErrors] = useState<LoginFormErrors>({})
  const [authError, setAuthError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Forgot Password Modal state
  const [isResetModalOpen, setIsResetModalOpen] = useState(false)
  const [resetEmail, setResetEmail] = useState('')
  const [resetEmailError, setResetEmailError] = useState<string | undefined>()
  const [isResetSubmitting, setIsResetSubmitting] = useState(false)
  const [resetSuccess, setResetSuccess] = useState(false)

  const validateLogin = (): boolean => {
    const nextErrors: LoginFormErrors = {}
    const trimmedEmail = email.trim()

    if (!trimmedEmail) {
      nextErrors.email = 'Business email is required.'
    } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
      nextErrors.email = 'Enter a valid business email address.'
    }

    if (!password) {
      nextErrors.password = 'Password is required.'
    } else if (password.length < 8) {
      nextErrors.password = 'Password must be at least 8 characters.'
    }

    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setAuthError(null)

    if (!validateLogin()) return

    setIsSubmitting(true)

    // UI-only simulated sign-in transition (no backend API)
    window.setTimeout(() => {
      setIsSubmitting(false)

      if (email.trim().toLowerCase() === 'error@flowpilot.ai') {
        setAuthError(
          'Invalid email or password. Please verify your workspace credentials and try again.',
        )
        return
      }

      navigate('/dashboard')
    }, 600)
  }

  const handleFillDemoCredentials = () => {
    setEmail('alex.morgan@acme-ops.com')
    setPassword('Enterpris3!2026')
    setErrors({})
    setAuthError(null)
  }

  const handleOpenResetModal = () => {
    setResetEmail(email.trim())
    setResetEmailError(undefined)
    setResetSuccess(false)
    setIsResetModalOpen(true)
  }

  const handleResetSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = resetEmail.trim()

    if (!trimmed) {
      setResetEmailError('Please enter your business email.')
      return
    }
    if (!EMAIL_PATTERN.test(trimmed)) {
      setResetEmailError('Enter a valid business email address.')
      return
    }

    setResetEmailError(undefined)
    setIsResetSubmitting(true)

    window.setTimeout(() => {
      setIsResetSubmitting(false)
      setResetSuccess(true)
    }, 500)
  }

  return (
    <AuthLayout>
      <Card className="border-slate-200/90 bg-white shadow-sm rounded-2xl">
        <CardContent className="p-6 sm:p-8">
          <div className="mb-6">
            <h1 className="text-xl font-semibold tracking-tight text-navy-900">
              Sign in to your workspace
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              Access your automation workflows, data pipelines, and execution logs.
            </p>
          </div>

          {authError && (
            <Alert
              variant="error"
              title="Sign in failed"
              onDismiss={() => setAuthError(null)}
              className="mb-5"
            >
              {authError}
            </Alert>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <Input
              label="Business Email"
              type="email"
              name="email"
              autoComplete="email"
              placeholder="name@company.com"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value)
                if (errors.email) setErrors((prev) => ({ ...prev, email: undefined }))
              }}
              error={errors.email}
              leftIcon={<Mail className="h-4 w-4" aria-hidden="true" />}
              required
            />

            <Input
              label="Password"
              type="password"
              name="password"
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value)
                if (errors.password) setErrors((prev) => ({ ...prev, password: undefined }))
              }}
              error={errors.password}
              leftIcon={<Lock className="h-4 w-4" aria-hidden="true" />}
              required
            />

            <div className="flex items-center justify-between gap-2 pt-0.5">
              <Checkbox
                label="Remember Me"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />

              <button
                type="button"
                onClick={handleOpenResetModal}
                className="text-sm font-medium text-brand-600 hover:text-brand-700 transition-colors cursor-pointer"
              >
                Forgot Password?
              </button>
            </div>

            <div className="pt-2">
              <Button
                type="submit"
                fullWidth
                size="lg"
                isLoading={isSubmitting}
                loadingText="Signing in..."
                rightIcon={<ArrowRight className="h-4 w-4" aria-hidden="true" />}
              >
                Sign In
              </Button>
            </div>
          </form>

          <div className="mt-5 flex items-center justify-between rounded-lg border border-slate-200/80 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600">
            <span>Demo preview credentials:</span>
            <button
              type="button"
              onClick={handleFillDemoCredentials}
              className="inline-flex items-center gap-1 font-semibold text-brand-600 hover:text-brand-700 cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Fill demo
            </button>
          </div>
        </CardContent>
      </Card>

      <p className="mt-6 text-center text-sm text-slate-600">
        Don&apos;t have a FlowPilot AI workspace?{' '}
        <Link
          to="/register"
          className="font-semibold text-navy-900 underline decoration-brand-300 underline-offset-4 hover:text-brand-600 transition-colors"
        >
          Create Account
        </Link>
      </p>

      {/* Forgot Password Modal (Frontend UI only) */}
      <Modal
        isOpen={isResetModalOpen}
        onClose={() => setIsResetModalOpen(false)}
        title="Reset your password"
        description="Enter your business email to receive workspace recovery instructions."
        footer={
          resetSuccess ? (
            <Button onClick={() => setIsResetModalOpen(false)}>Done</Button>
          ) : (
            <>
              <Button
                variant="outline"
                onClick={() => setIsResetModalOpen(false)}
                disabled={isResetSubmitting}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                form="reset-password-form"
                isLoading={isResetSubmitting}
                loadingText="Sending..."
              >
                Send reset link
              </Button>
            </>
          )
        }
      >
        {resetSuccess ? (
          <Alert variant="success" title="Reset instructions prepared">
            If a FlowPilot AI workspace exists for <strong>{resetEmail}</strong>, recovery
            instructions will be sent shortly.
          </Alert>
        ) : (
          <form id="reset-password-form" onSubmit={handleResetSubmit} noValidate>
            <Input
              label="Business Email"
              type="email"
              placeholder="name@company.com"
              value={resetEmail}
              onChange={(e) => {
                setResetEmail(e.target.value)
                if (resetEmailError) setResetEmailError(undefined)
              }}
              error={resetEmailError}
              leftIcon={<Mail className="h-4 w-4" aria-hidden="true" />}
              required
            />
          </form>
        )}
      </Modal>
    </AuthLayout>
  )
}
