class BudgetAllocation {
  final double needs;
  final double wants;
  final double savings;

  const BudgetAllocation({
    this.needs = 50.0,
    this.wants = 30.0,
    this.savings = 20.0,
  });

  factory BudgetAllocation.fromJson(Map<String, dynamic> json) {
    return BudgetAllocation(
      needs: (json['needs'] as num?)?.toDouble() ?? 50.0,
      wants: (json['wants'] as num?)?.toDouble() ?? 30.0,
      savings: (json['savings'] as num?)?.toDouble() ?? 20.0,
    );
  }

  Map<String, dynamic> toJson() => {
        'needs': needs,
        'wants': wants,
        'savings': savings,
      };
}

class UserModel {
  final String id;
  final String username;
  final String email;
  final String fullName;
  final String occupation;
  final double monthlyIncome;
  final double currentSavings;
  final BudgetAllocation budgetAllocation;
  final bool onboardingCompleted;
  final DateTime createdAt;

  const UserModel({
    required this.id,
    required this.username,
    required this.email,
    required this.fullName,
    required this.occupation,
    required this.monthlyIncome,
    required this.currentSavings,
    required this.budgetAllocation,
    required this.onboardingCompleted,
    required this.createdAt,
  });

  factory UserModel.fromJson(Map<String, dynamic> json) {
    return UserModel(
      id: json['id']?.toString() ?? '',
      username: json['username']?.toString() ?? '',
      email: json['email']?.toString() ?? '',
      fullName: json['full_name']?.toString() ?? '',
      occupation: json['occupation']?.toString() ?? 'Mahasiswa',
      monthlyIncome: (json['monthly_income'] as num?)?.toDouble() ?? 0.0,
      currentSavings: (json['current_savings'] as num?)?.toDouble() ?? 0.0,
      budgetAllocation: json['budget_allocation'] is Map<String, dynamic>
          ? BudgetAllocation.fromJson(json['budget_allocation'] as Map<String, dynamic>)
          : const BudgetAllocation(),
      onboardingCompleted: json['onboarding_completed'] == true,
      createdAt: DateTime.tryParse(json['created_at']?.toString() ?? '') ?? DateTime.now(),
    );
  }
}
