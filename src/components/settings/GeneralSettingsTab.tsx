import { useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Building2, Mail, Globe, Upload, Trash2 } from 'lucide-react'
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
  CardFooter,
} from '../ui/Card'
import { Input } from '../ui/Input'
import { Select } from '../ui/Select'
import { Button } from '../ui/Button'
import { Alert } from '../ui/Alert'
import {
  INDUSTRY_OPTIONS,
  INITIAL_COMPANY_PROFILE,
  type CompanyProfileData,
} from '../../data/mockSettings'

type ProfileErrors = Partial<
  Record<'companyName' | 'businessEmail' | 'website' | 'logo', string>
>

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const MAX_LOGO_BYTES = 2 * 1024 * 1024

/**
 * General Settings tab containing the Company Profile form and logo upload UI.
 */
export function GeneralSettingsTab() {
  const logoInputRef = useRef<HTMLInputElement>(null)

  const [savedProfile, setSavedProfile] = useState<CompanyProfileData>(
    INITIAL_COMPANY_PROFILE,
  )
  const [draft, setDraft] = useState<CompanyProfileData>(INITIAL_COMPANY_PROFILE)
  const [errors, setErrors] = useState<ProfileErrors>({})
  const [isSaving, setIsSaving] = useState(false)
  const [banner, setBanner] = useState<{
    variant: 'success' | 'error'
    text: string
  } | null>(null)

  const isDirty = JSON.stringify(draft) !== JSON.stringify(savedProfile)

  const updateField = <K extends keyof CompanyProfileData>(
    field: K,
    value: CompanyProfileData[K],
  ) => {
    setDraft((prev) => ({ ...prev, [field]: value }))
    if (field in errors) {
      setErrors((prev) => ({ ...prev, [field]: undefined }))
    }
    if (banner) setBanner(null)
  }

  const handleLogoChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return

    const validTypes = ['image/png', 'image/jpeg', 'image/svg+xml', 'image/webp']
    if (!validTypes.includes(file.type)) {
      setErrors((prev) => ({
        ...prev,
        logo: 'Please select a PNG, JPG, SVG, or WebP image.',
      }))
      return
    }

    if (file.size > MAX_LOGO_BYTES) {
      setErrors((prev) => ({
        ...prev,
        logo: 'Logo image must be 2 MB or smaller.',
      }))
      return
    }

    const reader = new FileReader()
    reader.onload = () => {
      setErrors((prev) => ({ ...prev, logo: undefined }))
      setDraft((prev) => ({
        ...prev,
        logoDataUrl: typeof reader.result === 'string' ? reader.result : null,
        logoFileName: file.name,
      }))
    }
    reader.readAsDataURL(file)
  }

  const validate = (): boolean => {
    const nextErrors: ProfileErrors = {}

    if (draft.companyName.trim().length < 2) {
      nextErrors.companyName = 'Company name must be at least 2 characters.'
    }

    if (!draft.businessEmail.trim()) {
      nextErrors.businessEmail = 'Business email is required.'
    } else if (!EMAIL_PATTERN.test(draft.businessEmail.trim())) {
      nextErrors.businessEmail = 'Enter a valid business email address.'
    }

    if (draft.website.trim()) {
      try {
        const parsed = new URL(draft.website.trim())
        if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
          nextErrors.website = 'Website URL must start with http:// or https://.'
        }
      } catch {
        nextErrors.website = 'Enter a valid website URL (e.g. https://acme-ops.com).'
      }
    }

    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSave = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setBanner(null)

    if (!validate()) {
      setBanner({
        variant: 'error',
        text: 'Please correct the highlighted company profile fields before saving.',
      })
      return
    }

    setIsSaving(true)
    window.setTimeout(() => {
      setIsSaving(false)
      setSavedProfile(draft)
      setBanner({
        variant: 'success',
        text: 'Company profile updated for this workspace (frontend demo).',
      })
    }, 500)
  }

  const handleCancel = () => {
    setDraft(savedProfile)
    setErrors({})
    setBanner(null)
  }

  const companyInitials = draft.companyName
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? '')
    .join('') || 'AP'

  return (
    <Card className="rounded-2xl border-slate-200/90 shadow-2xs">
      <CardHeader>
        <CardTitle>Company Profile</CardTitle>
        <CardDescription>
          Manage your organization identity and public workspace metadata.
        </CardDescription>
      </CardHeader>

      <form onSubmit={handleSave} noValidate>
        <CardContent className="space-y-6">
          {banner && (
            <Alert
              variant={banner.variant}
              onDismiss={() => setBanner(null)}
            >
              {banner.text}
            </Alert>
          )}

          {/* Company Logo Upload UI */}
          <div className="flex flex-col gap-4 rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-4">
              {draft.logoDataUrl ? (
                <img
                  src={draft.logoDataUrl}
                  alt="Company logo preview"
                  className="h-14 w-14 rounded-xl border border-slate-200 bg-white object-cover shadow-2xs"
                />
              ) : (
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-navy-900 text-base font-semibold text-white shadow-2xs">
                  {companyInitials}
                </div>
              )}

              <div>
                <p className="text-sm font-semibold text-navy-900">Company Logo</p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {draft.logoFileName
                    ? `Selected: ${draft.logoFileName}`
                    : 'PNG, JPG, or SVG up to 2 MB.'}
                </p>
                {errors.logo && (
                  <p className="mt-1 text-xs font-medium text-rose-600" role="alert">
                    {errors.logo}
                  </p>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <input
                ref={logoInputRef}
                type="file"
                accept="image/png,image/jpeg,image/svg+xml,image/webp"
                onChange={handleLogoChange}
                className="hidden"
                aria-label="Upload company logo"
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => logoInputRef.current?.click()}
                leftIcon={<Upload className="h-3.5 w-3.5" />}
              >
                Upload Logo
              </Button>
              {draft.logoDataUrl && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    setDraft((prev) => ({
                      ...prev,
                      logoDataUrl: null,
                      logoFileName: null,
                    }))
                  }
                  leftIcon={<Trash2 className="h-3.5 w-3.5 text-rose-600" />}
                >
                  Remove
                </Button>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Company name"
              value={draft.companyName}
              onChange={(e) => updateField('companyName', e.target.value)}
              error={errors.companyName}
              leftIcon={<Building2 className="h-4 w-4" />}
              required
            />

            <Input
              label="Business email"
              type="email"
              value={draft.businessEmail}
              onChange={(e) => updateField('businessEmail', e.target.value)}
              error={errors.businessEmail}
              leftIcon={<Mail className="h-4 w-4" />}
              required
            />

            <Select
              label="Industry"
              value={draft.industry}
              onChange={(e) => updateField('industry', e.target.value)}
              options={INDUSTRY_OPTIONS}
            />

            <Input
              label="Website"
              type="url"
              placeholder="https://company.com"
              value={draft.website}
              onChange={(e) => updateField('website', e.target.value)}
              error={errors.website}
              leftIcon={<Globe className="h-4 w-4" />}
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="company-description"
              className="block text-sm font-medium text-navy-900"
            >
              Company description
            </label>
            <textarea
              id="company-description"
              rows={3}
              value={draft.description}
              onChange={(e) => updateField('description', e.target.value)}
              placeholder="Describe how your organization uses FlowPilot AI automation workflows..."
              className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 transition-colors focus:border-brand-600 focus:outline-none focus:ring-4 focus:ring-brand-500/15"
            />
            <p className="text-xs text-slate-500">
              Displayed internally on workspace onboarding summaries and audit reports.
            </p>
          </div>
        </CardContent>

        <CardFooter className="justify-end gap-2.5">
          <Button
            type="button"
            variant="outline"
            onClick={handleCancel}
            disabled={!isDirty || isSaving}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            isLoading={isSaving}
            loadingText="Saving..."
            disabled={!isDirty && !isSaving}
          >
            Save Changes
          </Button>
        </CardFooter>
      </form>
    </Card>
  )
}
