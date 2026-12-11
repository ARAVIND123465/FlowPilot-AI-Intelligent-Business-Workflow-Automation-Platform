import { useMemo, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  User,
  Mail,
  Building2,
  Lock,
  ArrowRight,
  Sparkles,
  Check,
  CheckCircle2,
} from 'lucide-react'
import { AuthLayout } from '../../layouts/AuthLayout'
import { Card, CardContent } from '../../components/ui/Card'
import { Input } from '../../components/ui/Input'
import { Checkbox } from '../../components/ui/Checkbox'
import { Button } from '../../components/ui/Button'
import { Alert } from '../../components/ui/Alert'
import { Modal } from '../../components/ui/Modal'
import { cn } from '../../utils/cn'

interface RegisterFormValues {
  fullName: string
  email: string
  companyName: string
  password: string
  confirmPassword: string
  acceptTerms: boolean
}

type RegisterFormErrors = Partial<Record<keyof RegisterFormValues, string>>

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function getWorkspaceSlug(companyName: string): string {
  const slug = companyName
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
  return slug || 'your-company'
}

/**
 * FlowPilot AI enterprise SaaS registration page reusing LoginPage's AuthLayout,
 * clean white card system, dark navy typography, and frontend-only validation.
 */
export function RegisterPage() {
  const navigate = useNavigate()

  const [values, setValues] = useState<RegisterFormValues>({
    fullName: '',
    email: '',
    companyName: '',
    password: '',
    confirmPassword: '',
    acceptTerms: true,
  })
  const [errors, setErrors] = useState<RegisterFormErrors>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isSuccess, setIsSuccess] = useState(false)
  const [isTermsOpen, setIsTermsOpen] = useState(false)

  const workspaceSlug = useMemo(
    () => getWorkspaceSlug(values.companyName),
    [values.companyName],
  )

  const passwordChecks = useMemo(() => {
    const pw = values.password
    return [
      { label: 'At least 8 characters', met: pw.length >= 8 },
      {
        label: 'Upper & lowercase letters',
        met: /[a-z]/.test(pw) && /[A-Z]/.test(pw),
      },
      { label: 'Number or special symbol', met: /[\d\W_]/.test(pw) },
    ]
  }, [values.password])

  const passwordScore = passwordChecks.filter((c) => c.met).length

  const updateField = <K extends keyof RegisterFormValues>(
    field: K,
    value: RegisterFormValues[K],
  ) => {
    setValues((prev) => ({ ...prev, [field]: value }))
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: undefined }))
    }
    if (field === 'password' && errors.confirmPassword && values.confirmPassword) {
      setErrors((prev) => ({ ...prev, confirmPassword: undefined }))
    }
  }

  const validate = (): boolean => {
    const nextErrors: RegisterFormErrors = {}

    if (!values.fullName.trim()) {
      nextErrors.fullName = 'Full name is required.'
    } else if (values.fullName.trim().length < 2) {
      nextErrors.fullName = 'Full name must be at least 2 characters.'
    }

    const trimmedEmail = values.email.trim()
    if (!trimmedEmail) {
      nextErrors.email = 'Business email is required.'
    } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
      nextErrors.email = 'Enter a valid business email address.'
    }

    if (!values.companyName.trim()) {
      nextErrors.companyName = 'Company name is required.'
    } else if (values.companyName.trim().length < 2) {
      nextErrors.companyName = 'Company name must be at least 2 characters.'
    }

    if (!values.password) {
      nextErrors.password = 'Password is required.'
    } else if (values.password.length < 8) {
      nextErrors.password = 'Password must be at least 8 characters.'
    }

    if (!values.confirmPassword) {
      nextErrors.confirmPassword = 'Please confirm your password.'
    } else if (values.confirmPassword !== values.password) {
      nextErrors.confirmPassword = 'Passwords do not match.'
    }

    if (!values.acceptTerms) {
      nextErrors.acceptTerms = 'Please accept the workspace terms to continue.'
    }

    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitError(null)

    if (!validate()) return

    setIsSubmitting(true)

    // Frontend-only demo simulation (no backend API or database)
    window.setTimeout(() => {
      setIsSubmitting(false)

      if (values.email.trim().toLowerCase() === 'taken@flowpilot.ai') {
        setSubmitError(
          'An account with this business email already exists. Please sign in instead.',
        )
        return
      }

      setIsSuccess(true)
    }, 650)
  }

  const handleFillDemo = () => {
    setValues({
      fullName: 'Jordan Vance',
      email: 'jordan.vance@northstar-ops.com',
      companyName: 'Northstar Operations',
      password: 'Northstar!2026',
      confirmPassword: 'Northstar!2026',
      acceptTerms: true,
    })
    setErrors({})
    setSubmitError(null)
  }

  return (
    <AuthLayout>
      <Card className="border-slate-200/90 bg-white shadow-sm rounded-2xl">
        <CardContent className="p-6 sm:p-8">
          {isSuccess ? (
            <div className="space-y-5 py-2 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-600 ring-1 ring-emerald-200">
                <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
              </div>

              <div className="space-y-1.5">
                <h1 className="text-xl font-semibold tracking-tight text-navy-900">
                  Workspace account created
                </h1>
                <p className="text-sm text-slate-600">
                  Your demo workspace for{' '}
                  <strong className="text-navy-900">{values.companyName.trim()}</strong>{' '}
                  is ready.
                </p>
              </div>

              <Alert variant="success" title="Provisioning complete (Demo)">
                Account registered for <strong>{values.email.trim()}</strong> at{' '}
                <span className="font-mono text-xs">
                  app.flowpilot.ai/{workspaceSlug}
                </span>
                .
              </Alert>

              <div className="flex flex-col gap-2.5 pt-1 sm:flex-row">
                <Button
                  fullWidth
                  onClick={() => navigate('/login')}
                  rightIcon={<ArrowRight className="h-4 w-4" aria-hidden="true" />}
                >
                  Continue to Sign In
                </Button>
                <Button
                  variant="outline"
                  fullWidth
                  onClick={() => {
                    setIsSuccess(false)
                    setErrors({})
                  }}
                >
                  Edit details
                </Button>
              </div>
            </div>
          ) : (
            <>
              <div className="mb-6">
                <h1 className="text-xl font-semibold tracking-tight text-navy-900">
                  Create your workspace
                </h1>
                <p className="mt-1 text-sm text-slate-500">
                  Provision an isolated automation workspace for your organization.
                </p>
              </div>

              {submitError && (
                <Alert
                  variant="error"
                  title="Unable to create account"
                  onDismiss={() => setSubmitError(null)}
                  className="mb-5"
                >
                  {submitError}
                </Alert>
              )}

              <form onSubmit={handleSubmit} noValidate className="space-y-4">
                <Input
                  label="Full Name"
                  type="text"
                  name="fullName"
                  autoComplete="name"
                  placeholder="Alex Morgan"
                  value={values.fullName}
                  onChange={(e) => updateField('fullName', e.target.value)}
                  error={errors.fullName}
                  leftIcon={<User className="h-4 w-4" aria-hidden="true" />}
                  required
                />

                <Input
                  label="Business Email"
                  type="email"
                  name="email"
                  autoComplete="email"
                  placeholder="name@company.com"
                  value={values.email}
                  onChange={(e) => updateField('email', e.target.value)}
                  error={errors.email}
                  leftIcon={<Mail className="h-4 w-4" aria-hidden="true" />}
                  required
                />

                <Input
                  label="Company Name"
                  type="text"
                  name="companyName"
                  autoComplete="organization"
                  placeholder="Acme Operations Inc."
                  value={values.companyName}
                  onChange={(e) => updateField('companyName', e.target.value)}
                  error={errors.companyName}
                  hint={`Workspace URL: app.flowpilot.ai/${workspaceSlug}`}
                  leftIcon={<Building2 className="h-4 w-4" aria-hidden="true" />}
                  required
                />

                <div className="space-y-2">
                  <Input
                    label="Password"
                    type="password"
                    name="password"
                    autoComplete="new-password"
                    placeholder="Create a strong password"
                    value={values.password}
                    onChange={(e) => updateField('password', e.target.value)}
                    error={errors.password}
                    leftIcon={<Lock className="h-4 w-4" aria-hidden="true" />}
                    required
                  />

                  {values.password.length > 0 && (
                    <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-3 space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-navy-800">
                          Password strength
                        </span>
                        <span
                          className={cn(
                            'font-semibold',
                            passwordScore === 3
                              ? 'text-emerald-600'
                              : passwordScore === 2
                                ? 'text-amber-600'
                                : 'text-rose-600',
                          )}
                        >
                          {passwordScore === 3
                            ? 'Strong'
                            : passwordScore === 2
                              ? 'Fair'
                              : 'Weak'}
                        </span>
                      </div>
                      <div className="grid grid-cols-3 gap-1.5" aria-hidden="true">
                        {[1, 2, 3].map((step) => (
                          <div
                            key={step}
                            className={cn(
                              'h-1.5 rounded-full transition-colors duration-150',
                              passwordScore >= step
                                ? passwordScore === 3
                                  ? 'bg-emerald-500'
                                  : passwordScore === 2
                                    ? 'bg-amber-500'
                                    : 'bg-rose-500'
                                : 'bg-slate-200',
                            )}
                          />
                        ))}
                      </div>
                      <ul className="grid grid-cols-1 gap-1 pt-0.5">
                        {passwordChecks.map((rule) => (
                          <li
                            key={rule.label}
                            className={cn(
                              'flex items-center gap-1.5 text-xs',
                              rule.met ? 'text-emerald-700' : 'text-slate-500',
                            )}
                          >
                            <Check
                              className={cn(
                                'h-3.5 w-3.5 shrink-0',
                                rule.met ? 'text-emerald-600' : 'text-slate-300',
                              )}
                              aria-hidden="true"
                            />
                            <span>{rule.label}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                <Input
                  label="Confirm Password"
                  type="password"
                  name="confirmPassword"
                  autoComplete="new-password"
                  placeholder="Re-enter your password"
                  value={values.confirmPassword}
                  onChange={(e) => updateField('confirmPassword', e.target.value)}
                  error={errors.confirmPassword}
                  leftIcon={<Lock className="h-4 w-4" aria-hidden="true" />}
                  required
                />

                <div className="space-y-1 pt-0.5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <Checkbox
                      label="I agree to the FlowPilot AI Enterprise Terms"
                      checked={values.acceptTerms}
                      onChange={(e) => updateField('acceptTerms', e.target.checked)}
                    />
                    <button
                      type="button"
                      onClick={() => setIsTermsOpen(true)}
                      className="mt-0.5 shrink-0 text-xs font-medium text-brand-600 hover:text-brand-700 cursor-pointer"
                    >
                      View summary
                    </button>
                  </div>
                  {errors.acceptTerms && (
                    <p className="text-xs font-medium text-rose-600" role="alert">
                      {errors.acceptTerms}
                    </p>
                  )}
                </div>

                <div className="pt-2">
                  <Button
                    type="submit"
                    fullWidth
                    size="lg"
                    isLoading={isSubmitting}
                    loadingText="Creating account..."
                    rightIcon={<ArrowRight className="h-4 w-4" aria-hidden="true" />}
                  >
                    Create Account
                  </Button>
                </div>
              </form>

              <div className="mt-5 flex items-center justify-between rounded-lg border border-slate-200/80 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600">
                <span>Demo preview credentials:</span>
                <button
                  type="button"
                  onClick={handleFillDemo}
                  className="inline-flex items-center gap-1 font-semibold text-brand-600 hover:text-brand-700 cursor-pointer"
                >
                  <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  Fill demo
                </button>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <p className="mt-6 text-center text-sm text-slate-600">
        Already have a FlowPilot AI workspace?{' '}
        <Link
          to="/login"
          className="font-semibold text-navy-900 underline decoration-brand-300 underline-offset-4 hover:text-brand-600 transition-colors"
        >
          Sign In
        </Link>
      </p>

      {/* Enterprise Terms Summary Modal */}
      <Modal
        isOpen={isTermsOpen}
        onClose={() => setIsTermsOpen(false)}
        title="FlowPilot AI Enterprise Terms Summary"
        description="Key data handling and workspace governance commitments."
        footer={
          <Button
            onClick={() => {
              updateField('acceptTerms', true)
              setIsTermsOpen(false)
            }}
          >
            Acknowledge &amp; Close
          </Button>
        }
      >
        <div className="space-y-3 text-sm text-slate-600 leading-relaxed">
          <p>
            <strong className="text-navy-900">Tenant Isolation:</strong> Each FlowPilot AI
            organization operates in a logically isolated workspace with
            role-based access control.
          </p>
          <p>
            <strong className="text-navy-900">Data Processing:</strong> Uploaded CSV
            and Excel files are processed strictly for configured automation
            workflows and retained per your workspace policy.
          </p>
          <p>
            <strong className="text-navy-900">Audit Trail:</strong> Every workflow
            trigger and execution event is recorded with immutable timestamps for
            operational compliance.
          </p>
        </div>
      </Modal>
    </AuthLayout>
  )
}
