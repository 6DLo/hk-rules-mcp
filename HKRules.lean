import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.ClaimAudit
import HKRules.Rules.IRD.CarriedInterest2026
import HKRules.Rules.Cap117.StampDuty
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap57.Continuous468
import HKRules.Rules.Cap622.AnnualReturn
import HKRules.Rules.IRD.Tax2026
import HKRules.Rules.ImmD.TalentVisas
import HKRules.Rules.Cap581.DepositProtection
import HKRules.Rules.IRD.FundRoundTrip2026
import HKRules.Rules.Cap622.Sch3Reporting
import HKRules.Rules.HKEX.Ch14Notifiable
import HKRules.Rules.Cap310.BusinessRegistration
import HKRules.Rules.Cap7.SduTenancy
import HKRules.Rules.Cap338.SmallClaims
import HKRules.Rules.Cap485.MpfContribution
import HKRules.Rules.IRD.FundTransition2026
import HKRules.Rules.IRD.MachineryDepreciation
import HKRules.Rules.IRD.Fihv2026
import HKRules.Rules.IRD.Ufe2026
import HKRules.Rules.Cap622.AgmDeadline
import HKRules.Rules.HousingAuthority.Eligibility2026
import HKRules.Rules.Cap57.SeveranceLsp
import HKRules.Rules.Cap57.LeaveAndSmw
import HKRules.Rules.SFC.FrrCapital
import HKRules.Rules.Cap282.EmployeesComp
import HKRules.Rules.SFC.PiPrivatePlacement
import HKRules.Rules.ImmD.EligibleUniversities
import HKRules.Rules.ImmD.OrdinaryResidence7Yr
import HKRules.Rules.IRD.SalariesDeductions
import HKRules.Rules.IRD.PropertyTax2026
import HKRules.Rules.AgentEconomics.DemandIndex
import HKRules.Rules.HKEX.Ch14AConnected
import HKRules.Rules.Cap622.ConsolidationDistributable
import HKRules.Rules.IRD.BepsHkmtt2025
import HKRules.Rules.Cap380.PwifExGratia
import HKRules.Rules.HKMA.MortgageLtvDsr
import HKRules.Rules.ImmD.NewCies2026
import HKRules.Rules.Cap91.LegalAidMeans

/-!
  Root library entrypoint importing the core verified Hong Kong statutory modules.
  Drop-in modules under `HKRules/Rules/` are auto-discovered by `lakefile.toml` globs.
-/
